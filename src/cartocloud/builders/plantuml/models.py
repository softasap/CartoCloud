"""
Data models for PlantUML Diagram Builder.

This module defines the core data structures used throughout the PlantUML
diagram builder, including object definitions, scan results, and diagram
objects.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Literal

# Type aliases (Python 3.12+ syntax)
type LibraryName = Literal["awslib20", "awslib14", "aws", "classy-c4"]
type IncludePath = str
type ObjectName = str
type DiagramText = str


class ParseError(Exception):
    """Raised when a PlantUML file cannot be parsed."""

    pass


class GenerationError(Exception):
    """Raised when code generation fails."""

    pass


@dataclass
class ObjectDefinition:
    """A parsed PlantUML object definition.

    Represents a single object extracted from a PlantUML stdlib file,
    including its name, include path, parameter information, and type.
    """

    name: ObjectName
    include_path: IncludePath
    library: LibraryName
    min_params: int
    max_params: int
    base_type: str | None
    is_participant: bool
    is_container: bool

    @property
    def optional_params(self) -> int:
        """Number of optional parameters."""
        return self.max_params - self.min_params


@dataclass
class ScanResult:
    """Result of scanning a PlantUML stdlib directory."""

    library: LibraryName
    objects: dict[ObjectName, ObjectDefinition]
    common_files: list[IncludePath]
    scan_duration: float

    @property
    def object_count(self) -> int:
        """Number of objects found during scan."""
        return len(self.objects)


@dataclass
class PlantUMLObject:
    """Base class for all PlantUML diagram objects.

    Provides common attributes and methods for all objects that can appear
    in a PlantUML diagram.
    """

    alias: str
    label: str
    children: list["PlantUMLObject"] = field(default_factory=list)
    include_path: IncludePath | None = None
    is_container: bool = False

    def add_child(self, child: "PlantUMLObject") -> "PlantUMLObject":
        """Add a child object. Returns self for chaining."""
        if not self.is_container:
            msg = f"{self.__class__.__name__} is not a container"
            raise ValueError(msg)
        self.children.append(child)
        return self

    def render(self, indent: int = 0) -> str:
        """Render this object as PlantUML text. Must be overridden."""
        msg = f"{self.__class__.__name__}.render() must be implemented"
        raise NotImplementedError(msg)


@dataclass
class StdLibObject(PlantUMLObject):
    """Object from a PlantUML stdlib family.

    Extends PlantUMLObject with library-specific information and include
    dependency tracking.
    """

    library: LibraryName | None = None
    common_includes: list[IncludePath] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Validate library is set."""
        if self.library is None:
            msg = "library must be set"
            raise ValueError(msg)

    def get_all_includes(self) -> set[IncludePath]:
        """Get all includes needed for this object."""
        includes: set[IncludePath] = set(self.common_includes)
        if self.include_path:
            includes.add(self.include_path)
        return includes


@dataclass
class Note(PlantUMLObject):
    """A PlantUML note for adding text annotations to diagrams.

    Notes are rendered as standalone PlantUML notes and can be linked to
    other objects using dashed lines.

    Example:
        note = Note(alias="note1", label="Important information")
        builder.add(note)
        builder.link(some_object, note, DOTTED)
    """

    include_path: IncludePath | None = None  # Notes don't have includes

    def render(self, indent: int = 0) -> str:
        """Render the note as PlantUML text.

        Returns:
            PlantUML note definition: note "text" as alias
        """
        # Handle multi-line notes by escaping newlines
        label_escaped = self.label.replace("\n", "\\n")
        return f'note "{label_escaped}" as {self.alias}'
