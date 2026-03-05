"""
Diagram builder for PlantUML diagrams.

Provides fluent API for constructing PlantUML diagrams programmatically.
"""

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from cartocloud.builders.plantuml.models import PlantUMLObject

if TYPE_CHECKING:
    from cartocloud.builders.plantuml.links import Link, LinkSpec


@dataclass(frozen=True)
class Diagram:
    """Immutable PlantUML diagram.

    Created by DiagramBuilder.build() and used by DiagramRenderer.
    """

    title: str
    objects: tuple[PlantUMLObject, ...]
    links: tuple["Link", ...] = ()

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

    def get_all_referenced_aliases(self) -> set[str]:
        """Return set of all object aliases referenced by links.

        Returns:
            Set of aliases that are referenced in links
        """
        aliases: set[str] = set()
        for link in self.links:
            aliases.add(link.source)
            aliases.add(link.target)
        return aliases


@dataclass
class DiagramBuilder:
    """Fluent builder for PlantUML diagrams."""

    title: str
    root_objects: list[PlantUMLObject] = field(default_factory=list)
    _links: list["Link"] = field(default_factory=list, init=False, repr=False)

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

    def _extract_alias(self, ref: str | PlantUMLObject) -> str:
        """Extract alias from a PlantUMLObject or return string alias.

        Args:
            ref: PlantUMLObject instance or string alias

        Returns:
            The alias string

        Raises:
            ValueError: If ref is empty string
        """
        if isinstance(ref, PlantUMLObject):
            return ref.alias
        if isinstance(ref, str):
            if not ref:
                msg = "alias cannot be empty"
                raise ValueError(msg)
            return ref
        msg = f"Expected PlantUMLObject or str, got {type(ref).__name__}"
        raise TypeError(msg)

    def link(
        self,
        from_ref: str | PlantUMLObject,
        to_ref: str | PlantUMLObject,
        spec: "LinkSpec",
    ) -> "DiagramBuilder":
        """Add a link between two objects in the diagram.

        Args:
            from_ref: Alias string OR PlantUMLObject for source
            to_ref: Alias string OR PlantUMLObject for target
            spec: Link specification defining appearance

        Returns:
            self for method chaining

        Raises:
            ValueError: If from_ref or to_ref is empty string
            ValueError: If string alias is not found in builder (at any level)
        """
        from cartocloud.builders.plantuml.links import Link

        # Extract aliases with validation
        from_alias = self._extract_alias(from_ref)

        # For string aliases, validate that object exists (search nested too)
        if isinstance(from_ref, str):
            if not self._find_at_any_level(from_alias):
                msg = f"Object with alias '{from_ref}' not found"
                raise ValueError(msg)

        to_alias = self._extract_alias(to_ref)

        # For string aliases, validate that object exists (search nested too)
        if isinstance(to_ref, str):
            if not self._find_at_any_level(to_alias):
                msg = f"Object with alias '{to_alias}' not found"
                raise ValueError(msg)

        # Create and store the link
        link = Link(source=from_alias, target=to_alias, spec=spec)
        self._links.append(link)
        return self

    def _find_at_any_level(self, alias: str) -> bool:
        """Check if an object with the given alias exists at any level.

        Args:
            alias: The alias to search for

        Returns:
            True if found in root_objects or any nested children
        """
        def exists_in_tree(obj: PlantUMLObject) -> bool:
            if obj.alias == alias:
                return True
            for child in obj.children:
                if exists_in_tree(child):
                    return True
            return False

        return any(exists_in_tree(obj) for obj in self.root_objects)

    def find(self, alias: str) -> PlantUMLObject | None:
        """Find an object in the builder by its alias.

        Args:
            alias: The alias to search for

        Returns:
            The PlantUMLObject with matching alias, or None if not found
        """
        for obj in self.root_objects:
            if obj.alias == alias:
                return obj
        return None

    def build(self) -> Diagram:
        """Build an immutable Diagram from this builder.

        Returns:
            Immutable Diagram with current objects

        Raises:
            ValueError: If any link references non-existent objects
        """
        # Collect all object aliases (including children recursively)
        object_aliases: set[str] = set()

        def collect_aliases(obj: PlantUMLObject) -> None:
            """Recursively collect aliases from an object and its children."""
            object_aliases.add(obj.alias)
            for child in obj.children:
                collect_aliases(child)

        for obj in self.root_objects:
            collect_aliases(obj)

        # Validate all link references exist
        missing_refs: set[str] = set()
        for link in self._links:
            if link.source not in object_aliases:
                missing_refs.add(link.source)
            if link.target not in object_aliases:
                missing_refs.add(link.target)

        if missing_refs:
            msg = f"Link references non-existent objects: {', '.join(sorted(missing_refs))}"
            raise ValueError(msg)

        return Diagram(
            title=self.title,
            objects=tuple(self.root_objects),
            links=tuple(self._links),
        )


# Import StdLibObject for type checking
from cartocloud.builders.plantuml.models import StdLibObject
