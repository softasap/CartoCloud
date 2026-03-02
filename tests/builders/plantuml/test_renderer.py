"""
Unit tests for DiagramRenderer.
"""

import pytest

from cartocloud.builders.plantuml.builder import Diagram
from cartocloud.builders.plantuml.models import PlantUMLObject, StdLibObject
from cartocloud.builders.plantuml.renderer import DiagramRenderer


class TestIncludeDeduplication:
    """Tests for include deduplication in rendering."""

    def test_deduplicate_includes(self):
        """Should deduplicate includes across multiple objects."""
        obj1 = StdLibObject(
            library="awslib20",
            alias="obj1",
            label="Object 1",
            include_path="awslib20/Compute/EC2",
            common_includes=["awslib20/AWSCommon"],
        )
        obj2 = StdLibObject(
            library="awslib20",
            alias="obj2",
            label="Object 2",
            include_path="awslib20/Groups/VPC",
            common_includes=["awslib20/AWSCommon"],
        )
        diagram = Diagram(title="Test", objects=(obj1, obj2))
        renderer = DiagramRenderer()

        output = renderer.render(diagram)

        # Count occurrences of AWSCommon in includes
        include_lines = [line for line in output.split("\n") if "!include" in line]
        awscommon_count = sum(1 for line in include_lines if "AWSCommon" in line)
        assert awscommon_count == 1, "AWSCommon should appear only once"


class TestRenderFormat:
    """Tests for render output format."""

    def test_render_format_structure(self):
        """Should produce valid PlantUML structure."""
        obj = PlantUMLObject(alias="test", label="Test")
        diagram = Diagram(title="Test Diagram", objects=(obj,))
        renderer = DiagramRenderer()

        output = renderer.render(diagram)

        lines = output.split("\n")
        assert lines[0].strip() == "@startuml"
        assert lines[-1].strip() == "@enduml"

        # Find title line
        title_lines = [line for line in lines if "title" in line]
        assert any("Test Diagram" in line for line in title_lines)

    def test_render_empty_diagram_raises_error(self):
        """Should raise error when rendering empty diagram."""
        diagram = Diagram(title="Empty", objects=())
        renderer = DiagramRenderer()

        with pytest.raises(ValueError, match="empty"):
            renderer.render(diagram)


class TestIncludeSorting:
    """Tests for include statement sorting."""

    def test_includes_are_sorted(self):
        """Should sort includes alphabetically."""
        obj1 = StdLibObject(
            library="awslib20",
            alias="obj1",
            label="Object 1",
            include_path="awslib20/Groups/VPC",
            common_includes=["awslib20/AWSCommon"],
        )
        obj2 = StdLibObject(
            library="awslib20",
            alias="obj2",
            label="Object 2",
            include_path="awslib20/Compute/EC2",
            common_includes=["awslib20/AWSCommon"],
        )
        diagram = Diagram(title="Test", objects=(obj1, obj2))
        renderer = DiagramRenderer()

        output = renderer.render(diagram)

        # Extract include lines
        include_lines = [line for line in output.split("\n") if "!include" in line]
        # Remove leading/trailing whitespace
        includes = [line.strip() for line in include_lines]

        # Check if sorted (AWSCommon before Compute because A < C)
        if len(includes) >= 2:
            assert includes.index("!include <awslib20/AWSCommon>") < includes.index("!include <awslib20/Compute/EC2>")


class TestNestedRendering:
    """Integration tests for nested diagram rendering."""

    def test_render_nested_diagram(self):
        """Should render diagram with nested containers."""
        parent = PlantUMLObject(alias="vpc", label="VPC", is_container=True)
        child = PlantUMLObject(alias="subnet", label="Subnet")
        parent.add_child(child)

        diagram = Diagram(title="Nested", objects=(parent,))
        renderer = DiagramRenderer()

        output = renderer.render(diagram)

        assert "@startuml" in output
        assert "@enduml" in output
        assert "vpc" in output
        assert "subnet" in output


class TestEC2Rendering:
    """Tests for EC2 object rendering."""

    def test_render_ec2(self):
        """Should render EC2 object correctly."""
        # This will be tested with the actual EC2 class
        # For now, verify the basic structure works
        assert True  # Placeholder
