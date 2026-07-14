"""Unit tests for highlevel_4p1 graph-fetch + selection logic (FR-003/006/007/014).

Uses a fake Neo4j connection (no live DB) to test grouping, project filtering,
ASG-name Environment recovery, standalone attribution, and liveness filtering
deterministically.
"""

from src.inventory_shared.cartography_loader import load_highlevel_view


class FakeConn:
    """Minimal Neo4jConnection stand-in: returns canned rows by query substring."""

    def __init__(self, connected: bool = True):
        self.connected = connected
        # keyed by a substring unique to each HIGHLEVEL_* query
        self.responses = {}

    def run_query(self, query, params=None, database=None):
        for marker, rows in self.responses.items():
            if marker in query:
                return rows
        return []


def _prod_eu_conn() -> FakeConn:
    conn = FakeConn()
    conn.responses["ATTACHED_TO"] = [  # VPC+IGW query
        {"vpc_id": "vpc-0a8f", "cidr": "10.20.0.0/16",
         "region": "eu-west-1", "igw_ids": ["igw-aaa"]},
    ]
    conn.responses["d:Database"] = [  # RDS query (union label)
        {"identifier": "premapp-prod-eu-db", "engine": "postgres",
         "endpoint": "db.example.rds.amazonaws.com"},
    ]
    conn.responses["EXPOSE"] = [  # LB query (no TargetGroup node)
        {"name": "premapp-prod-eu-nlb", "dns_name": "nlb.example.elb.amazonaws.com",
         "lb_type": "network", "target_ids": ["i-1", "i-2"]},
    ]
    conn.responses["a.name STARTS WITH"] = [  # ASG query (env via name prefix)
        {"asg": "premapp-prod-eu-runtime-hosts", "instance_id": "i-1",
         "instance_type": "c6i.8xlarge", "state": "running",
         "az": "eu-west-1a", "name": "runtime", "project": "premapp"},
        {"asg": "premapp-prod-eu-runtime-hosts", "instance_id": "i-2",
         "instance_type": "c6i.8xlarge", "state": "running",
         "az": "eu-west-1b", "name": "runtime", "project": "premapp"},
        {"asg": "premapp-prod-eu-runtime-hosts", "instance_id": "i-other",
         "instance_type": "c6i.8xlarge", "state": "running",
         "az": "eu-west-1a", "name": "x", "project": "otherproject"},
        {"asg": "premapp-prod-eu-runtime-hosts", "instance_id": "i-stale",
         "instance_type": "c6i.8xlarge", "state": "terminated",
         "az": "eu-west-1a", "name": "stale", "project": "premapp"},
    ]
    conn.responses["NOT (i)-[:MEMBER_AUTO_SCALE_GROUP]"] = [  # standalone
        {"instance_id": "i-bastion", "instance_type": "t3.micro",
         "state": "running", "az": "eu-west-1a", "name": "bastion"},
    ]
    return conn


class TestHighlevelSelection:
    def test_asg_members_recovered_via_name_and_grouped(self):
        view = load_highlevel_view(_prod_eu_conn(), "premapp-prod-eu", "premapp")
        assert len(view.autoscaling_groups) == 1
        asg = view.autoscaling_groups[0]
        assert asg.name == "premapp-prod-eu-runtime-hosts"
        ids = {m.instance_id for m in asg.members}
        assert ids == {"i-1", "i-2"}

    def test_cross_project_member_filtered_out(self):
        view = load_highlevel_view(_prod_eu_conn(), "premapp-prod-eu", "premapp")
        all_member_ids = {m.instance_id for asg in view.autoscaling_groups for m in asg.members}
        assert "i-other" not in all_member_ids  # project=otherproject excluded (FR-003)

    def test_terminated_excluded(self):
        view = load_highlevel_view(_prod_eu_conn(), "premapp-prod-eu", "premapp")
        all_member_ids = {m.instance_id for asg in view.autoscaling_groups for m in asg.members}
        assert "i-stale" not in all_member_ids  # FR-014

    def test_standalone_not_duplicated_in_asg(self):
        view = load_highlevel_view(_prod_eu_conn(), "premapp-prod-eu", "premapp")
        standalone_ids = {m.instance_id for m in view.standalone_instances}
        asg_ids = {m.instance_id for asg in view.autoscaling_groups for m in asg.members}
        assert standalone_ids == {"i-bastion"}
        assert standalone_ids.isdisjoint(asg_ids)  # FR-006

    def test_vpc_igw_lb_db_populated(self):
        view = load_highlevel_view(_prod_eu_conn(), "premapp-prod-eu", "premapp")
        assert view.vpc is not None and view.vpc.vpc_id == "vpc-0a8f"
        assert [g.igw_id for g in view.internet_gateways] == ["igw-aaa"]
        assert len(view.load_balancers) == 1
        assert view.load_balancers[0].registered_instances == ["i-1", "i-2"]
        assert len(view.databases) == 1

    def test_region_derived_from_vpc(self):
        view = load_highlevel_view(_prod_eu_conn(), "premapp-prod-eu", "premapp")
        assert view.region == "eu-west-1"

    def test_found_counts(self):
        view = load_highlevel_view(_prod_eu_conn(), "premapp-prod-eu", "premapp")
        assert view.found_counts["asg_members"] == 2
        assert view.found_counts["standalone_instances"] == 1
        assert view.found_counts["databases"] == 1

    def test_unavailable_connection_returns_empty_with_note(self):
        view = load_highlevel_view(FakeConn(connected=False), "premapp-dev", "premapp")
        assert view.is_empty
        assert view.notes  # connection-unavailable note surfaced


class TestSparseEnvironment:
    """premapp-dev has no tagged VPC/IGW; renderer must still return LB/DB/compute."""

    def test_dev_renders_without_tagged_network(self):
        conn = FakeConn()
        conn.responses["ATTACHED_TO"] = []  # no tagged VPC
        conn.responses["d:Database"] = [
            {"identifier": "premapp-dev-db", "engine": "postgres", "endpoint": None},
        ]
        conn.responses["EXPOSE"] = [
            {"name": "premapp-dev-nlb", "dns_name": None, "lb_type": "network", "target_ids": []},
        ]
        conn.responses["a.name STARTS WITH"] = []
        conn.responses["NOT (i)-[:MEMBER_AUTO_SCALE_GROUP]"] = []
        view = load_highlevel_view(conn, "premapp-dev", "premapp")
        assert view.vpc is None
        assert view.internet_gateways == []
        assert len(view.databases) == 1
        assert len(view.load_balancers) == 1
        assert not view.is_empty  # FR-012: tolerates missing network
