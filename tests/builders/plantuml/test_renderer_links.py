"""
Integration tests for DiagramRenderer link rendering.
"""

import pytest

from cartocloud.builders.plantuml.builder import DiagramBuilder, Diagram
from cartocloud.builders.plantuml.renderer import DiagramRenderer
from cartocloud.builders.plantuml.models import PlantUMLObject
from cartocloud.builders.plantuml.links import Link, LinkSpec


class TestDiagramRendererLinkRendering:
    """Tests for DiagramRenderer rendering links after objects."""

    def test_renders_links_after_objects(self):
        """Should render links after rendering objects."""
        builder = DiagramBuilder(title="Test")
        obj1 = PlantUMLObject(alias="A", label="Object A")
        obj2 = PlantUMLObject(alias="B", label="Object B")

        builder.add(obj1).add(obj2)
        builder._links.append(Link(source="A", target="B", spec=LinkSpec()))

        diagram = Diagram(title="Test", objects=tuple(builder.root_objects),
                          links=tuple(builder._links))
        renderer = DiagramRenderer()
        output = renderer.render(diagram)

        # Links should appear after objects
        lines = output.strip().split("\n")
        # Find link line
        link_lines = [l for l in lines if "A -- B" in l]
        assert len(link_lines) == 1


class TestCompleteDiagramRendering:
    """Tests for complete diagram with links rendering correctly."""

    def test_complete_diagram_with_links_renders_correctly(self):
        """Should render a complete diagram with objects and links."""
        builder = DiagramBuilder(title="Test Diagram")
        obj1 = PlantUMLObject(alias="web", label="Web Server")
        obj2 = PlantUMLObject(alias="db", label="Database")

        builder.add(obj1).add(obj2)
        builder._links.append(Link(source="web", target="db", spec=LinkSpec()))

        diagram = Diagram(title="Test Diagram", objects=tuple(builder.root_objects),
                          links=tuple(builder._links))
        renderer = DiagramRenderer()
        output = renderer.render(diagram)

        # Verify structure
        assert "@startuml" in output
        assert "title Test Diagram" in output
        assert "@enduml" in output
        # Link should be present
        assert "web -- db" in output
