"""
Diagram renderer for PlantUML diagrams.

Renders Diagram objects as valid PlantUML text with includes,
title, and object definitions.
"""

from dataclasses import dataclass

from cartocloud.builders.plantuml.builder import Diagram
from cartocloud.builders.plantuml.models import PlantUMLObject


@dataclass
class DiagramRenderer:
    """Renders Diagram objects as PlantUML text."""

    def render(self, diagram: Diagram) -> str:
        """Render a complete diagram as PlantUML text.

        Args:
            diagram: Diagram to render

        Returns:
            Complete PlantUML text with @startuml/@enduml tags

        Raises:
            ValueError: If diagram is empty (no objects)
        """
        if not diagram.objects:
            msg = "Cannot render empty diagram"
            raise ValueError(msg)

        lines: list[str] = ["@startuml", ""]

        # Add includes
        for include in sorted(diagram.get_all_includes()):
            lines.append(f"!include <{include}>")

        lines.append("")
        lines.append(f"title {diagram.title}")
        lines.append("")

        # Render objects
        for obj in diagram.objects:
            rendered = self._render_object(obj)
            lines.append(rendered)

        # Render links after objects
        for link in diagram.links:
            lines.append(link.render())

        lines.append("")
        lines.append("@enduml")

        return "\n".join(lines) + "\n"

    def _render_object(self, obj: PlantUMLObject, indent: int = 0) -> str:
        """Render a single object and its children.

        Args:
            obj: Object to render
            indent: Indentation level

        Returns:
            Rendered PlantUML text
        """
        # Use the object's render method if it has one and is implemented
        if hasattr(obj, 'render') and callable(getattr(obj, 'render')):
            try:
                return obj.render(indent)
            except NotImplementedError:
                # Base class render() not implemented, use fallback
                pass

        # Fallback to default rendering logic
        prefix = "  " * indent

        if obj.is_container:
            # Render container with nested children
            lines: list[str] = []
            header = f'{prefix}{obj.__class__.__name__}({obj.alias}, "{obj.label}")'
            if not obj.children:
                # Empty container: opening brace, then closing brace on separate line
                return f"{header} {{\n{prefix}}}"
            lines.append(f"{header} {{")
            for child in obj.children:
                lines.append(self._render_object(child, indent + 1))
            # Closing brace on its own line
            lines.append(f"{prefix}}}")
            return "\n".join(lines)
        else:
            # Render atomic object
            return f'{prefix}{obj.__class__.__name__}({obj.alias}, "{obj.label}")'

    def _collect_includes(self, diagram: Diagram) -> set[str]:
        """Collect all includes from diagram objects.

        Args:
            diagram: Diagram to collect includes from

        Returns:
            Set of include paths
        """
        return diagram.get_all_includes()
