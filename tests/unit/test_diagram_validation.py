"""Unit tests for the diagram-syntax validators (highlevel_4p1, FR-011/SC-003).

Covers the regression where the old ``validate_mermaid_syntax`` rejected a valid
``flowchart LR`` + ``subgraph`` diagram, plus PlantUML structural checks and the
shared skip-on-invalid contract.
"""

from src.inventory_shared.template_context import (
    _validate_and_write_diagram,
    validate_mermaid_syntax,
    validate_plantuml_syntax,
)


VALID_PLANTUML = """@startuml
skinparam shadowing false
title Hello
rectangle "VPC\nvpc-1" as vpc <<VPC>> {
  node "LB\nlb1" as lb
  database "RDS\ndb1" as rds
}
lb --> rds : reads
@enduml
"""

VALID_MERMAID = """flowchart LR
  inet(((Internet)))
  subgraph vpc_0 ["VPC<br/>vpc-1"]
    lb_0["Load Balancer<br/>lb1"]
    rds_0[("RDS<br/>db1")]
  end
  inet -- HTTPS --> lb_0
"""


class TestPlantumlValidator:
    def test_accepts_valid_deployment_diagram(self):
        result = validate_plantuml_syntax(VALID_PLANTUML)
        assert result.ok, result.reasons

    def test_rejects_empty(self):
        assert validate_plantuml_syntax("").ok is False

    def test_rejects_missing_startuml(self):
        bad = "@enduml\nnode n\n"
        assert validate_plantuml_syntax(bad).ok is False

    def test_rejects_misordered_markers(self):
        bad = "@enduml\nnode n\n@startuml\n"
        assert validate_plantuml_syntax(bad).ok is False

    def test_rejects_unbalanced_braces(self):
        bad = "@startuml\nrectangle \"VPC\" as vpc {\nnode n\n@enduml\n"
        result = validate_plantuml_syntax(bad)
        assert result.ok is False
        assert any("brace" in r for r in result.reasons)


class TestMermaidValidator:
    def test_accepts_flowchart_lr_with_subgraph(self):
        """Regression: the old validator rejected valid flowchart+subgraph."""
        result = validate_mermaid_syntax(VALID_MERMAID)
        assert result.ok, result.reasons

    def test_rejects_empty(self):
        assert validate_mermaid_syntax("").ok is False

    def test_rejects_missing_declaration(self):
        bad = "subgraph x\n  a[\"a\"]\nend\n"
        assert validate_mermaid_syntax(bad).ok is False

    def test_rejects_unbalanced_subgraph_end(self):
        bad = "flowchart LR\nsubgraph vpc [\"VPC\"]\n  a[\"a\"]\n"
        result = validate_mermaid_syntax(bad)
        assert result.ok is False
        assert any("subgraph" in r for r in result.reasons)

    def test_accepts_graph_variant(self):
        assert validate_mermaid_syntax("graph TD\n  a[\"a\"]\n").ok is True


class TestValidateAndWriteDiagram:
    def test_writes_valid_content(self, tmp_path):
        out = tmp_path / "diagram.puml"
        written = _validate_and_write_diagram(VALID_PLANTUML, out, "PlantUML", validate_plantuml_syntax)
        assert written is True
        assert out.read_text() == VALID_PLANTUML

    def test_skips_invalid_content(self, tmp_path):
        out = tmp_path / "bad.puml"
        written = _validate_and_write_diagram("no markers", out, "PlantUML", validate_plantuml_syntax)
        assert written is False
        assert not out.exists()

    def test_creates_parent_dirs(self, tmp_path):
        out = tmp_path / "nested" / "dir" / "diagram.mmd"
        written = _validate_and_write_diagram(VALID_MERMAID, out, "Mermaid", validate_mermaid_syntax)
        assert written is True
        assert out.exists()
