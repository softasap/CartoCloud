"""
PlantUML Diagram Builder

A Python-based PlantUML diagram builder that scans PlantUML stdlib repositories,
generates Python dataclass hierarchies, and provides a fluent API for building
and rendering cloud infrastructure diagrams.
"""

from cartocloud.builders.plantuml.builder import Diagram, DiagramBuilder
from cartocloud.builders.plantuml.links import (
    BracketStyle,
    DirectionHint,
    HeadKind,
    LabelPlacement,
    LineKind,
    Link,
    LinkSpec,
    InlineStyleMode,
    Orientation,
    ZeroMarkerKind,
)
from cartocloud.builders.plantuml.models import (
    DiagramText,
    IncludePath,
    LibraryName,
    Note,
    ObjectDefinition,
    ObjectName,
    ParseError,
    PlantUMLObject,
    ScanResult,
    StdLibObject,
)
from cartocloud.builders.plantuml.presets import (
    ASSOCIATION,
    COMPOSITION,
    DATA_FLOW,
    DEPENDENCY,
)
from cartocloud.builders.plantuml.renderer import DiagramRenderer
from cartocloud.builders.plantuml.scanner import PlantUMLScanner

__all__ = [
    # Builder & Renderer
    "Diagram",
    "DiagramBuilder",
    "DiagramRenderer",
    # Models
    "ObjectDefinition",
    "PlantUMLObject",
    "ScanResult",
    "StdLibObject",
    "Note",
    "ParseError",
    # Type aliases (models)
    "DiagramText",
    "IncludePath",
    "LibraryName",
    "ObjectName",
    # Links
    "Link",
    "LinkSpec",
    # Link type aliases
    "LineKind",
    "HeadKind",
    "ZeroMarkerKind",
    "DirectionHint",
    "Orientation",
    "LabelPlacement",
    "BracketStyle",
    "InlineStyleMode",
    # Link presets
    "ASSOCIATION",
    "DEPENDENCY",
    "DATA_FLOW",
    "COMPOSITION",
    # Scanner
    "PlantUMLScanner",
]
