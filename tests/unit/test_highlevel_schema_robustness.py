"""Contract tests: the HIGHLEVEL Cypher queries are schema-robust (constitution V).

The queries must union Cartography label variants and use the documented
relationship paths so the renderer survives schema variance across
Cartography versions / deployments.
"""

from src.inventory_shared.neo4j_queries import (
    HIGHLEVEL_ASG_QUERY,
    HIGHLEVEL_DATABASE_QUERY,
    HIGHLEVEL_LOADBALANCER_QUERY,
    HIGHLEVEL_STANDALONE_QUERY,
    HIGHLEVEL_VPC_IGW_QUERY,
)


class TestSchemaRobustness:
    def test_vpc_query_selects_by_both_tags(self):
        q = HIGHLEVEL_VPC_IGW_QUERY
        assert "AWSTag {key:'Environment'" in q
        assert "AWSTag {key:'Project'" in q
        assert "AWSInternetGateway" in q and "ATTACHED_TO" in q

    def test_database_query_unions_label(self):
        """Database OR RDSInstance (premapp uses Database; others RDSInstance)."""
        q = HIGHLEVEL_DATABASE_QUERY
        assert "d:Database OR d:RDSInstance" in q
        assert "endpoint" in q  # coalesce(endpoint_address, endpoint)

    def test_loadbalancer_query_unions_label_and_uses_indirect_hop(self):
        """No TargetGroup node: LB -> EC2PrivateIp <- ENI <- EC2Instance."""
        q = HIGHLEVEL_LOADBALANCER_QUERY
        assert "AWSLoadBalancerV2 OR lb:LoadBalancerV2" in q
        assert "EXPOSE" in q
        assert "EC2PrivateIp" in q
        assert "NetworkInterface" in q
        assert "NETWORK_INTERFACE" in q
        assert "TargetGroup" not in q

    def test_asg_query_matches_by_name_prefix(self):
        """ASG is untagged; env membership inferred from the name."""
        q = HIGHLEVEL_ASG_QUERY
        assert "a.name STARTS WITH" in q
        assert "MEMBER_AUTO_SCALE_GROUP" in q
        assert "terminated" in q  # liveness filter

    def test_standalone_query_excludes_asg_members(self):
        q = HIGHLEVEL_STANDALONE_QUERY
        assert "NOT (i)-[:MEMBER_AUTO_SCALE_GROUP]" in q
        assert "Project" in q
        assert "terminated" in q
