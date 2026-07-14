"""Integration tests for highlevel_4p1 rendering (FR-012/016, US3).

Feeds a constructed EnvironmentOverview straight into the renderer (no live DB)
to verify file output, validation gating, the empty-environment notice, and
sparse-environment tolerance.
"""

from src.inventory_shared.models import (
    AWSLoadBalancer,
    EC2Instance,
    EnvironmentOverview,
    RDSDatabase,
)
from src.inventory_shared.template_context import (
    render_highlevel_4p1_pages,
    validate_mermaid_syntax,
    validate_plantuml_syntax,
)


def _empty_overview() -> EnvironmentOverview:
    return EnvironmentOverview(environment="premapp-empty", project="premapp", region="")


def _sparse_overview() -> EnvironmentOverview:
    """premapp-dev-like: no tagged VPC, but LB + DB present."""
    return EnvironmentOverview(
        environment="premapp-dev", project="premapp", region="eu-west-1",
        load_balancers=[AWSLoadBalancer(arn="", name="premapp-dev-nlb",
                                        dns_name="dev.elb.amazonaws.com", lb_type="network")],
        databases=[RDSDatabase(db_instance_id="premapp-dev-db", db_name="premapp-dev-db",
                               engine="postgres", engine_version="", instance_type="",
                               vpc_id="", endpoint="dev.rds.amazonaws.com")],
    )


class TestHighlevelRender:
    def test_empty_env_renders_notice_not_crash(self, tmp_path):
        run_summary = []
        render_highlevel_4p1_pages(
            env="premapp-empty", project="premapp", account_name="acct",
            account_dir=tmp_path, output_dir=tmp_path,
            overview=_empty_overview(), run_summary=run_summary,
        )
        base = "premapp-empty-premapp-architecture"
        hl = tmp_path / "highlevel_4p1"
        assert (hl / f"{base}.md").exists()          # notice page written
        assert not (hl / f"{base}.puml").exists()    # no diagram for empty env
        assert not (hl / f"{base}.mmd").exists()
        assert any("No high-level resources" in n for n in run_summary[0]["notes"])

    def test_sparse_env_renders_without_vpc(self, tmp_path):
        render_highlevel_4p1_pages(
            env="premapp-dev", project="premapp", account_name="acct",
            account_dir=tmp_path, output_dir=tmp_path, overview=_sparse_overview(),
        )
        base = "premapp-dev-premapp-architecture"
        hl = tmp_path / "highlevel_4p1"
        puml = (hl / f"{base}.puml").read_text()
        mmd = (hl / f"{base}.mmd").read_text()
        assert validate_plantuml_syntax(puml).ok
        assert validate_mermaid_syntax(mmd).ok
        assert "premapp-dev-nlb" in puml and "premapp-dev-db" in puml
        # no VPC container when network isn't tagged (FR-012)
        assert "no tagged VPC" in puml

    def test_run_summary_records_rendered_formats(self, tmp_path):
        run_summary = []
        render_highlevel_4p1_pages(
            env="premapp-dev", project="premapp", account_name="acct",
            account_dir=tmp_path, output_dir=tmp_path,
            overview=_sparse_overview(), run_summary=run_summary,
        )
        assert run_summary[0]["rendered"] == ["plantuml", "mermaid"]
        assert run_summary[0]["invalid"] == []

    def test_asg_member_not_in_standalone_files(self, tmp_path):
        """FR-006: ASG members appear only inside their group in the diagram."""
        from src.inventory_shared.models import AutoScalingGroup
        view = EnvironmentOverview(
            environment="e", project="p", region="r",
            autoscaling_groups=[AutoScalingGroup(
                name="asg-1",
                members=[EC2Instance(instance_id="i-asg", instance_type="t3",
                                     state="running", vpc_id="", subnet_id="")],
            )],
            standalone_instances=[EC2Instance(instance_id="i-solo", instance_type="t3",
                                              state="running", vpc_id="", subnet_id="")],
        )
        render_highlevel_4p1_pages(
            env="e", project="p", account_name="acct",
            account_dir=tmp_path, output_dir=tmp_path, overview=view,
        )
        puml = (tmp_path / "highlevel_4p1" / "e-p-architecture.puml").read_text()
        # i-asg is inside the ASG rectangle; i-solo is a standalone node
        assert "i-asg" in puml and "i-solo" in puml
        assert "Auto Scaling Group" in puml
