"""Unit tests for highlevel_4p1 PlantUML + Mermaid generation + parity (FR-004/005/009/017).

Builds an EnvironmentOverview from the UNIFIED cloud models and asserts both
diagrams contain the same object set, both validate, low-level objects are
absent, and labels are sanitized.
"""

from src.inventory_shared.diagrams.highlevel_4p1 import (
    generate_highlevel_mermaid,
    generate_highlevel_plantuml,
)
from src.inventory_shared.models import (
    AWSLoadBalancer,
    AutoScalingGroup,
    EC2Instance,
    EnvironmentOverview,
    InternetGateway,
    RDSDatabase,
    VPC,
)
from src.inventory_shared.template_context import (
    validate_mermaid_syntax,
    validate_plantuml_syntax,
)


def _ec2(iid: str, name: str = "") -> EC2Instance:
    return EC2Instance(
        instance_id=iid, instance_type="c6i.8xlarge", state="running",
        vpc_id="", subnet_id="", tags={"Name": name} if name else {},
    )


def _overview() -> EnvironmentOverview:
    return EnvironmentOverview(
        environment="premapp-prod-eu", project="premapp", region="eu-west-1",
        vpc=VPC(vpc_id="vpc-0a8f", cidr_block="10.20.0.0/16"),
        internet_gateways=[InternetGateway(igw_id="igw-aaa")],
        load_balancers=[AWSLoadBalancer(arn="", name="premapp-prod-eu-nlb",
                                        dns_name="nlb.example.elb.amazonaws.com",
                                        lb_type="network")],
        autoscaling_groups=[AutoScalingGroup(
            name="premapp-prod-eu-runtime-hosts",
            members=[_ec2("i-1", "runtime"), _ec2("i-2", "runtime")],
        )],
        standalone_instances=[_ec2("i-bastion", "bastion")],
        databases=[RDSDatabase(
            db_instance_id="premapp-prod-eu-db", db_name="premapp-prod-eu-db",
            engine="postgres", engine_version="", instance_type="", vpc_id="",
            endpoint="db.example.rds.amazonaws.com",
        )],
    )


OBJECT_TOKENS = [
    "vpc-0a8f", "igw-aaa", "premapp-prod-eu-nlb",
    "premapp-prod-eu-runtime-hosts", "i-1", "i-2", "i-bastion",
    "premapp-prod-eu-db",
]


class TestHighlevelGeneration:
    def test_plantuml_valid(self):
        assert validate_plantuml_syntax(generate_highlevel_plantuml(_overview())).ok

    def test_mermaid_valid(self):
        assert validate_mermaid_syntax(generate_highlevel_mermaid(_overview())).ok

    def test_plantuml_contains_all_objects(self):
        puml = generate_highlevel_plantuml(_overview())
        for token in OBJECT_TOKENS:
            assert token in puml, f"PlantUML missing {token}"

    def test_mermaid_contains_all_objects(self):
        mmd = generate_highlevel_mermaid(_overview())
        for token in OBJECT_TOKENS:
            assert token in mmd, f"Mermaid missing {token}"

    def test_no_low_level_objects(self):
        """FR-005: subnets/SGs/route tables must not appear."""
        puml = generate_highlevel_plantuml(_overview())
        for forbidden in ("Subnet", "SecurityGroup", "RouteTable", "ECS"):
            assert forbidden not in puml

    def test_parity_same_object_set(self):
        """SC-007: both formats depict the same object tokens."""
        puml = generate_highlevel_plantuml(_overview())
        mmd = generate_highlevel_mermaid(_overview())
        for token in OBJECT_TOKENS:
            assert (token in puml) == (token in mmd)

    def test_sanitizes_label_breakers(self):
        """Resource labels containing [](){}| must be sanitized (contracts)."""
        view = EnvironmentOverview(
            environment="env", project="proj", region="r1",
            load_balancers=[AWSLoadBalancer(arn="", name="lb[1](x)",
                                            dns_name="d{y}|z", lb_type="network")],
        )
        puml = generate_highlevel_plantuml(view)
        mmd = generate_highlevel_mermaid(view)
        # The raw, unsanitized forms must NOT survive into either diagram
        for raw in ("lb[1]", "(x)", "d{y}", "|z"):
            assert raw not in puml, f"PlantUML label leaked {raw!r}"
            assert raw not in mmd, f"Mermaid label leaked {raw!r}"
        # The sanitized name survives
        assert "lb1x" in puml
        assert "lb1x" in mmd

    def test_handles_empty_view(self):
        view = EnvironmentOverview(environment="e", project="p", region="")
        puml = generate_highlevel_plantuml(view)
        mmd = generate_highlevel_mermaid(view)
        assert validate_plantuml_syntax(puml).ok
        assert validate_mermaid_syntax(mmd).ok
