# inventory_shared/diagrams/__init__.py
"""
Diagram generation modules for AWS inventory documentation.

Exports diagram generators for PlantUML and Mermaid formats.
"""

from .organization import generate_organization_plantuml, generate_organization_mermaid
from .vpc import (
    generate_vpc_plantuml,
    generate_vpc_mermaid,
    generate_vpc_overview_plantuml,
    generate_vpc_overview_mermaid,
)
from .instance import generate_instance_plantuml, generate_instance_mermaid

__all__ = [
    'generate_organization_plantuml',
    'generate_organization_mermaid',
    'generate_vpc_plantuml',
    'generate_vpc_mermaid',
    'generate_vpc_overview_plantuml',
    'generate_vpc_overview_mermaid',
    'generate_instance_plantuml',
    'generate_instance_mermaid',
]
