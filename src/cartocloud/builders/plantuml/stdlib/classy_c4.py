"""
ClassyC4Object - Base class for classy-c4 library objects.
"""

from dataclasses import dataclass

from cartocloud.builders.plantuml.models import StdLibObject


@dataclass
class ClassyC4Object(StdLibObject):
    """Base class for classy-c4 C4 model objects.

    C4 has multiple common files (Context, Container, etc.) which are
    included as needed.
    """

    common_includes: list[str] = []

    def __post_init__(self) -> None:
        self.library = "classy-c4"
