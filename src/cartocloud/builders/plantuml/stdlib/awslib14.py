"""
AWSLib14Object - Base class for awslib14 library objects.
"""

from dataclasses import dataclass, field

from cartocloud.builders.plantuml.models import StdLibObject


@dataclass
class AWSLib14Object(StdLibObject):
    """Base class for awslib14 objects.

    Automatically includes AWSCommon as a required dependency.
    """

    common_includes: list[str] = field(
        default_factory=lambda: ["awslib14/AWSCommon"]
    )

    def __post_init__(self) -> None:
        self.library = "awslib14"
