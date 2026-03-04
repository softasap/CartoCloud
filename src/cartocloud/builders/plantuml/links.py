"""
PlantUML link and arrow definitions.

This module provides classes and types for creating connections between
PlantUML diagram elements, including link specifications, arrow
construction, and preset configurations.

## Basic Usage

Create a simple solid link between two objects:

    from cartocloud.builders.plantuml import Link, LinkSpec

    spec = LinkSpec()  # defaults: solid line, no arrow
    link = Link(source="node1", target="node2", spec=spec)
    print(link.render())  # Output: node1 -- node2

## Custom Link Appearance

Customize link style with dashed line and arrow head:

    spec = LinkSpec(line_kind="dashed", head_kind="arrow")
    link = Link(source="client", target="server", spec=spec)
    print(link.render())  # Output: client ..> server

Add a label to the link:

    spec = LinkSpec(label="HTTPS")
    link = Link(source="web", target="api", spec=spec)
    print(link.render())  # Output: web -- api : HTTPS

## Zero Markers (Circle Endpoints)

Add circle markers at link ends:

    # Left marker
    spec = LinkSpec(zero_marker="left")
    link = Link(source="A", target="B", spec=spec)
    print(link.render())  # Output: A 0-- B

    # Right marker (UML composition style)
    spec = LinkSpec(zero_marker="right")
    link = Link(source="Container", target="Component", spec=spec)
    print(link.render())  # Output: Container --0 Component

    # Both ends
    spec = LinkSpec(zero_marker="both")
    link = Link(source="X", target="Y", spec=spec)
    print(link.render())  # Output: X 0--0 Y

## Advanced Styling

Use bracketed style for colors and thickness:

    spec = LinkSpec(
        line_kind="dashed",
        color="red",
        thickness=4,
        bracket_style="bracketed",
    )
    link = Link(source="foo", target="bar", spec=spec)
    print(link.render())  # Output: foo -red,dashed,thickness4- bar

Add direction hints:

    spec = LinkSpec(direction_hint="left")
    link = Link(source="A", target="B", spec=spec)
    print(link.render())  # Output: A -left- B

## Using Presets

The presets module provides common UML relationship configurations:

    from cartocloud.builders.plantuml import Link, LinkSpec, DEPENDENCY

    link = Link(source="ModuleA", target="ModuleB", spec=DEPENDENCY)
    print(link.render())  # Output: ModuleA ..> ModuleB

## Type Aliases

The following type aliases are available for type hints:

- LineKind: "solid" | "dashed" | "dotted" | "bold" | "hidden" | "plain"
- HeadKind: "none" | "arrow"
- ZeroMarkerKind: "none" | "left" | "right" | "both"
- DirectionHint: "none" | "left" | "right" | "up" | "down"
- Orientation: "auto" | "horizontal" | "vertical"
- LabelPlacement: "near" | "middle"
- BracketStyle: "none" | "bracketed"
- InlineStyleMode: "none" | "inlineArrow" | "inlineBracket"
"""

from dataclasses import dataclass
from typing import Literal

# Type aliases for link configuration
type LineKind = Literal["solid", "dashed", "dotted", "bold", "hidden", "plain"]
type HeadKind = Literal["none", "arrow"]
type ZeroMarkerKind = Literal["none", "left", "right", "both"]
type DirectionHint = Literal["none", "left", "right", "up", "down"]
type Orientation = Literal["auto", "horizontal", "vertical"]
type LabelPlacement = Literal["near", "middle"]
type BracketStyle = Literal["none", "bracketed"]
type InlineStyleMode = Literal["none", "inlineArrow", "inlineBracket"]

@dataclass(frozen=True)
class LinkSpec:
    """Defines the visual appearance of a PlantUML link.

    All attributes have sensible defaults. Only specify what you need
    to customize.

    Attributes:
        line_kind: Line style - "solid", "dashed", "dotted", "bold", "hidden", "plain"
        head_kind: Arrow head - "none" or "arrow"
        zero_marker: Circle markers - "none", "left", "right", "both"
        direction_hint: Layout hint - "none", "left", "right", "up", "down"
        orientation: Connector orientation - "auto", "horizontal", "vertical"
        label: Optional text label to display on the link
        label_placement: Where label appears - "near" or "middle"
        bracket_style: Whether to use bracketed style modifiers
        color: PlantUML color name or hex code
        thickness: Line thickness (positive integer)
        inline_style: Style encoding mode - "none", "inlineArrow", "inlineBracket"
    """

    line_kind: LineKind = "solid"
    head_kind: HeadKind = "none"
    zero_marker: ZeroMarkerKind = "none"
    direction_hint: DirectionHint = "none"
    orientation: Orientation = "auto"
    label: str | None = None
    label_placement: LabelPlacement = "middle"
    bracket_style: BracketStyle = "none"
    color: str | None = None
    thickness: int | None = None
    inline_style: InlineStyleMode = "none"

    def __post_init__(self) -> None:
        """Validate incompatible style combinations."""
        # Cannot mix inline arrow style with bracketed style
        if self.inline_style == "inlineArrow" and self.bracket_style == "bracketed":
            msg = "inlineArrow cannot be combined with bracketed style"
            raise ValueError(msg)

        # Validate thickness is positive if specified
        if self.thickness is not None and self.thickness <= 0:
            msg = "thickness must be positive"
            raise ValueError(msg)


@dataclass(frozen=True)
class Link:
    """Represents a connection between two PlantUML diagram elements.

    Links are immutable value objects that connect two objects by their aliases.
    The link's appearance is defined by a LinkSpec.

    Attributes:
        source: Alias of the source object (left side of arrow)
        target: Alias of the target object (right side of arrow)
        spec: Visual specification for the link
    """

    source: str
    target: str
    spec: LinkSpec

    def __post_init__(self) -> None:
        """Validate that source and target are non-empty strings."""
        if not self.source:
            msg = "source alias cannot be empty"
            raise ValueError(msg)
        if not self.target:
            msg = "target alias cannot be empty"
            raise ValueError(msg)

    def render(self) -> str:
        """Render the link as PlantUML arrow syntax.

        Returns:
            A single PlantUML statement: "<source> <arrow> <target> [: label]"
        """
        # Check if using bracketed style or inline bracket mode
        use_bracketed = (
            self.spec.bracket_style == "bracketed" or
            self.spec.inline_style == "inlineBracket"
        )

        if use_bracketed:
            # Bracketed style: source -modifiers- target [: label]
            bracketed = self._build_bracketed_style()

            # Apply arrow head after closing dash
            arrow = bracketed[:-1]  # Remove trailing dash
            if self.spec.head_kind == "arrow":
                arrow += ">"
            arrow += "-"  # Add back trailing dash

            result = f"{self.source} {arrow} {self.target}"

            # Add label
            if self.spec.label:
                result += f" : {self.spec.label}"

        elif self.spec.direction_hint != "none":
            # Direction hint without bracketed style
            hint = self._build_direction_hint()
            result = f"{self.source} {hint} {self.target}"

            # Add label
            if self.spec.label:
                result += f" : {self.spec.label}"

        elif self.spec.inline_style == "inlineArrow":
            # Inline arrow style: source -- target <style> label
            base = self._build_base_line()
            if self.spec.head_kind == "arrow":
                base += ">"

            result = f"{self.source} {base} {self.target}"

            # Build inline style prefix
            if self.spec.label:
                style_parts: list[str] = []

                if self.spec.color:
                    style_parts.append(f"{self.spec.color}line")
                    style_parts.append(f"text{self.spec.color}")

                if self.spec.line_kind == "bold":
                    style_parts.append(".bold")
                elif self.spec.line_kind == "dashed":
                    style_parts.append(".dashed")
                elif self.spec.line_kind == "dotted":
                    style_parts.append(".dotted")

                style_prefix = "".join(style_parts)
                result += f" {style_prefix} {self.spec.label}"

        else:
            # Basic rendering (solid, dashed, dotted with zero markers)
            arrow = self._build_base_line()

            # Apply arrow head
            if self.spec.head_kind == "arrow":
                arrow += ">"

            # Build the full statement: source arrow target [: label]
            result = f"{self.source} {arrow} {self.target}"

            # Add label after target (PlantUML syntax)
            if self.spec.label:
                result += f" : {self.spec.label}"

        return result

    def _build_base_line(self) -> str:
        """Build the base arrow connector (line + zero markers).

        Returns:
            Base arrow string without head or label.
        """
        # Determine base connector based on line kind and orientation
        if self.spec.line_kind == "dashed":
            # Dashed is represented by .. in PlantUML
            if self.spec.orientation == "horizontal":
                base = "."
            else:  # auto or vertical
                base = ".."
        elif self.spec.line_kind == "dotted":
            # Dotted is also .. in PlantUML (same as dashed for basic syntax)
            if self.spec.orientation == "horizontal":
                base = "."
            else:
                base = ".."
        elif self.spec.line_kind in ("bold", "hidden", "plain"):
            # These require bracketed style - simplified for now
            if self.spec.orientation == "horizontal":
                base = "-"
            else:
                base = "--"
        else:  # solid (default)
            if self.spec.orientation == "horizontal":
                base = "-"
            else:  # auto or vertical
                base = "--"

        # Apply zero markers
        if self.spec.zero_marker == "left":
            base = f"0{base}"
        elif self.spec.zero_marker == "right":
            base = f"{base}0"
        elif self.spec.zero_marker == "both":
            base = f"0{base}0"

        return base

    def _build_arrow_head(self) -> str:
        """Build the arrow head component.

        Returns:
            Arrow head string (">" or empty).
        """
        return ">" if self.spec.head_kind == "arrow" else ""

    def _build_label(self) -> str:
        """Build the label component.

        Returns:
            Label string with ": " prefix, or empty string if no label.
        """
        return f" : {self.spec.label}" if self.spec.label else ""

    def _build_bracketed_style(self) -> str:
        """Build bracketed style modifiers -color,dashed,thicknessN-.

        Returns:
            Bracketed style string or empty string if not using bracketed style.
        """
        # Only build bracketed style when explicitly requested
        if self.spec.bracket_style != "bracketed" and self.spec.inline_style != "inlineBracket":
            return ""

        # Build list of style tokens
        style_tokens: list[str] = []

        # Add color if specified
        if self.spec.color:
            style_tokens.append(self.spec.color)

        # Add line kind modifiers for non-solid lines
        if self.spec.line_kind in ("dashed", "dotted", "bold", "hidden", "plain"):
            style_tokens.append(self.spec.line_kind)

        # Add thickness if specified
        if self.spec.thickness:
            style_tokens.append(f"thickness{self.spec.thickness}")

        # Add direction hint if specified
        if self.spec.direction_hint != "none":
            style_tokens.append(self.spec.direction_hint)

        # Join tokens with commas and wrap in dashes
        if style_tokens:
            return f"-{','.join(style_tokens)}-"

        return "-"

    def _build_direction_hint(self) -> str:
        """Build direction hint without bracketed style.

        Returns:
            Direction hint string like '-left-' or empty string.
        """
        if self.spec.direction_hint == "none":
            return ""

        # Only use standalone direction hints when not in bracketed mode
        if self.spec.bracket_style == "bracketed" or self.spec.inline_style == "inlineBracket":
            return ""

        return f"-{self.spec.direction_hint}-"
