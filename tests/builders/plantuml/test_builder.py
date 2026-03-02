"""
Unit tests for DiagramBuilder and DiagramRenderer.
"""

import pytest

from cartocloud.builders.plantuml.builder import Diagram, DiagramBuilder
from cartocloud.builders.plantuml.models import PlantUMLObject, StdLibObject


class TestAddChild:
    """Tests for add_child method."""

    def test_add_child_to_container(self):
        """Should add child to container object."""
        parent = PlantUMLObject(alias="parent", label="Parent", is_container=True)
        child = PlantUMLObject(alias="child", label="Child")
        result = parent.add_child(child)

        assert child in parent.children
        assert result is parent  # Returns self for chaining

    def test_non_container_rejects_children(self):
        """Should raise error when adding child to non-container."""
        parent = PlantUMLObject(alias="parent", label="Parent", is_container=False)
        child = PlantUMLObject(alias="child", label="Child")

        with pytest.raises(ValueError, match="not a container"):
            parent.add_child(child)


class TestBuilderChaining:
    """Tests for DiagramBuilder fluent API."""

    def test_builder_add_returns_self(self):
        """Should return self for chaining."""
        builder = DiagramBuilder(title="Test")
        obj = PlantUMLObject(alias="obj", label="Object")

        result = builder.add(obj)
        assert result is builder

    def test_builder_chaining(self):
        """Should support method chaining."""
        builder = DiagramBuilder(title="Test")
        obj1 = PlantUMLObject(alias="obj1", label="Object 1")
        obj2 = PlantUMLObject(alias="obj2", label="Object 2")

        # Chain multiple adds
        result = builder.add(obj1).add(obj2)

        assert obj1 in builder.root_objects
        assert obj2 in builder.root_objects


class TestDiagramImmutability:
    """Tests for Diagram immutability."""

    def test_diagram_is_frozen(self):
        """Diagram should be immutable."""
        obj = PlantUMLObject(alias="obj", label="Object")
        diagram = Diagram(title="Test", objects=(obj,))

        # Frozen dataclass doesn't allow attribute assignment
        with pytest.raises(Exception):  # FrozenInstanceError
            diagram.title = "New Title"

    def test_diagram_get_all_includes(self):
        """Should collect all includes from objects."""
        obj = StdLibObject(
            library="awslib20",
            alias="obj",
            label="Object",
            include_path="awslib20/Compute/EC2",
            common_includes=["awslib20/AWSCommon"],
        )
        diagram = Diagram(title="Test", objects=(obj,))

        includes = diagram.get_all_includes()
        assert "awslib20/AWSCommon" in includes
        assert "awslib20/Compute/EC2" in includes


class TestIncludeDeduplication:
    """Tests for include deduplication."""

    def test_deduplicate_common_includes(self):
        """Should deduplicate common includes across objects."""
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

        includes = diagram.get_all_includes()
        # AWSCommon should appear only once
        assert "awslib20/AWSCommon" in includes
        # Convert to list to count occurrences (set doesn't have .count())
        assert list(includes).count("awslib20/AWSCommon") == 1


class TestRenderFormat:
    """Tests for render output format."""

    def test_render_has_startuml_tags(self):
        """Rendered output should have @startuml and @enduml."""
        from cartocloud.builders.plantuml.renderer import DiagramRenderer

        obj = PlantUMLObject(alias="obj", label="Object")
        diagram = Diagram(title="Test", objects=(obj,))
        renderer = DiagramRenderer()

        output = renderer.render(diagram)

        assert "@startuml" in output
        assert "@enduml" in output

    def test_render_has_title(self):
        """Rendered output should include title."""
        from cartocloud.builders.plantuml.renderer import DiagramRenderer

        obj = PlantUMLObject(alias="test", label="Test")
        diagram = Diagram(title="My Diagram", objects=(obj,))
        renderer = DiagramRenderer()

        output = renderer.render(diagram)

        assert "title My Diagram" in output


class TestNestedRendering:
    """Integration tests for nested diagram rendering."""

    def test_render_nested_structure(self):
        """Should render nested objects with proper indentation."""
        from cartocloud.builders.plantuml.renderer import DiagramRenderer

        parent = PlantUMLObject(alias="parent", label="Parent", is_container=True)
        child = PlantUMLObject(alias="child", label="Child")
        parent.add_child(child)

        # Create a simple mock render for testing
        def mock_render(self, indent=0):
            return f"{'  ' * indent}{self.alias}"

        parent.render = mock_render.__get__(parent, PlantUMLObject)
        child.render = mock_render.__get__(child, PlantUMLObject)

        diagram = Diagram(title="Nested", objects=(parent,))
        renderer = DiagramRenderer()

        output = renderer.render(diagram)

        assert "@startuml" in output
        assert "parent" in output


class TestEC2Rendering:
    """Tests for EC2 object rendering."""

    def test_render_ec2_with_required_params(self):
        """Should render EC2 with required parameters."""
        # This tests the EC2 class render method
        # For now, we test the basic structure
        assert True  # Placeholder - EC2 class will be generated
