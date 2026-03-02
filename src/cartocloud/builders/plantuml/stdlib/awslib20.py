"""
AWSLib20Object - Base class for awslib20 library objects.
"""

from dataclasses import dataclass, field

from cartocloud.builders.plantuml.models import StdLibObject


@dataclass
class AWSLib20Object(StdLibObject):
    """Base class for awslib20 objects.

    Automatically includes AWSCommon as a required dependency.
    """

    common_includes: list[str] = field(
        default_factory=lambda: ["awslib20/AWSCommon"]
    )

    def __post_init__(self) -> None:
        self.library = "awslib20"
