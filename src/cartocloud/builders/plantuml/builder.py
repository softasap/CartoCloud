"""
Diagram builder for PlantUML diagrams.

Provides fluent API for constructing PlantUML diagrams programmatically.
"""

from dataclasses import dataclass, field

from cartocloud.builders.plantuml.models import PlantUMLObject


@dataclass(frozen=True)
class Diagram:
    """Immutable PlantUML diagram.

    Created by DiagramBuilder.build() and used by DiagramRenderer.
    """

    title: str
    objects: tuple[PlantUMLObject, ...]

    def get_all_includes(self) -> set[str]:
        """Collect all unique includes from all objects recursively.

        Returns:
            Set of include paths
        """
        includes: set[str] = set()

        def collect_includes(obj: PlantUMLObject) -> None:
            """Recursively collect includes from an object."""
            if isinstance(obj, StdLibObject):
                includes.update(obj.common_includes)
            if obj.include_path:
                includes.add(obj.include_path)
            for child in obj.children:
                collect_includes(child)

        for obj in self.objects:
            collect_includes(obj)

        return includes


@dataclass
class DiagramBuilder:
    """Fluent builder for PlantUML diagrams."""

    title: str
    root_objects: list[PlantUMLObject] = field(default_factory=list)

    def add(self, obj: PlantUMLObject) -> "DiagramBuilder":
        """Add a root-level object to the diagram.

        Args:
            obj: PlantUMLObject to add

        Returns:
            self for method chaining

        Raises:
            ValueError: If obj.alias already exists in diagram
        """
        # Check for duplicate aliases
        for existing in self.root_objects:
            if existing.alias == obj.alias:
                msg = f"Duplicate alias: {obj.alias}"
                raise ValueError(msg)

        self.root_objects.append(obj)
        return self

    def build(self) -> Diagram:
        """Build an immutable Diagram from this builder.

        Returns:
            Immutable Diagram with current objects
        """
        return Diagram(title=self.title, objects=tuple(self.root_objects))


# Import StdLibObject for type checking
from cartocloud.builders.plantuml.models import StdLibObject
