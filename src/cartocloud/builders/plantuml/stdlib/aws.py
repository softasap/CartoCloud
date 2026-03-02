"""
AWSObject - Base class for legacy aws library objects.
"""

from dataclasses import dataclass, field

from cartocloud.builders.plantuml.models import StdLibObject


@dataclass
class AWSObject(StdLibObject):
    """Base class for legacy aws library objects.

    Automatically includes common as a required dependency.
    """

    common_includes: list[str] = field(default_factory=lambda: ["aws/common"])

    def __post_init__(self) -> None:
        self.library = "aws"
