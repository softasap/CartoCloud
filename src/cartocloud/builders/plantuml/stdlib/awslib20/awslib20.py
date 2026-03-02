"""
AWSLib20Object - Base class for awslib20 objects.
"""

from dataclasses import dataclass, field
from cartocloud.builders.plantuml.models import PlantUMLObject, StdLibObject

@dataclass
class AWSLib20Object(StdLibObject):
    """Base class for awslib20 objects."""

    common_includes: list[str] = field(default_factory=lambda: ['awslib20/AWSCommon'])

    def __post_init__(self) -> None:
        self.library = "awslib20"
