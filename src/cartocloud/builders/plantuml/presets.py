"""
Predefined link presets for common PlantUML relationship types.

This module provides ready-to-use LinkSpec configurations for common
UML and architecture diagram patterns.

## Available Presets

### ASSOCIATION

A simple association (solid line, no arrow head). Use for general
relationships between objects where directionality is not important.

    from cartocloud.builders.plantuml import Link, ASSOCIATION

    link = Link(source="ClassA", target="ClassB", spec=ASSOCIATION)
    print(link.render())  # Output: ClassA -- ClassB

### DEPENDENCY

A UML dependency relationship (dashed line with arrow). Use when one
element depends on another, such as import statements or "uses" relationships.

    from cartocloud.builders.plantuml import Link, DEPENDENCY

    link = Link(source="Client", target="Service", spec=DEPENDENCY)
    print(link.render())  # Output: Client ..> Service

### DATA_FLOW

A data flow relationship (solid line with arrow). Use for showing the
direction of data movement between components.

    from cartocloud.builders.plantuml import Link, DATA_FLOW

    link = Link(source="Producer", target="Consumer", spec=DATA_FLOW)
    print(link.render())  # Output: Producer --> Consumer

### COMPOSITION

A UML composition relationship (solid line with circle marker at target).
Use for "whole-part" relationships where the part cannot exist without
the whole.

    from cartocloud.builders.plantuml import Link, COMPOSITION

    link = Link(source="Order", target="OrderItem", spec=COMPOSITION)
    print(link.render())  # Output: Order --0 OrderItem

## Customizing Presets

Use dataclasses.replace() to customize a preset:

    from cartocloud.builders.plantuml import Link, DEPENDENCY
    import dataclasses

    # Create a custom dependency with a label
    custom_spec = dataclasses.replace(DEPENDENCY, label="imports")
    link = Link(source="Module", target="Dependency", spec=custom_spec)
    print(link.render())  # Output: Module ..> Dependency : imports

    # Create a colored data flow
    colored_flow = dataclasses.replace(DATA_FLOW, color="blue")
    link = Link(source="Source", target="Target", spec=colored_flow)
    # Output: Source --> Target (with bracketed blue color style)
"""

from cartocloud.builders.plantuml.links import LinkSpec

# Simple association (solid line, no arrow)
ASSOCIATION: LinkSpec = LinkSpec(line_kind="solid", head_kind="none")

# UML dependency (dashed line with arrow)
DEPENDENCY: LinkSpec = LinkSpec(line_kind="dashed", head_kind="arrow")

# Data flow (solid line with arrow)
DATA_FLOW: LinkSpec = LinkSpec(line_kind="solid", head_kind="arrow")

# Optional: Composition (filled diamond - represented with zero marker)
# Note: UML composition uses filled diamond, but we approximate with zero marker
COMPOSITION: LinkSpec = LinkSpec(
    line_kind="solid",
    head_kind="none",
    zero_marker="right",
)
