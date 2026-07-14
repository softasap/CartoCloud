"""Contract tests for highlevel_4p1 diagram validation (FR-011, --check-render)."""

from src.inventory_shared.template_context import (
    _validate_and_write_diagram,
    validate_plantuml_syntax,
)


class TestCheckRenderContract:
    def test_check_render_helper_handles_missing_dir(self, tmp_path):
        """_highlevel_check_render must not raise when the target dir is absent."""
        from src.generate_docs import _highlevel_check_render

        _highlevel_check_render(tmp_path / "does_not_exist")

    def test_skip_invalid_does_not_emit_file(self, tmp_path):
        """FR-011: an invalid diagram is skipped, not written."""
        out = tmp_path / "bad.puml"
        ok = _validate_and_write_diagram("garbage no markers", out, "PlantUML", validate_plantuml_syntax)
        assert ok is False
        assert not out.exists()

    def test_valid_diagram_is_written(self, tmp_path):
        out = tmp_path / "nested" / "ok.puml"
        ok = _validate_and_write_diagram(
            "@startuml\nnode n\n@enduml\n", out, "PlantUML", validate_plantuml_syntax
        )
        assert ok is True
        assert out.exists()
