"""
CloudFrontParticipant - Generated from NetworkingContentDelivery/CloudFront
"""

from dataclasses import dataclass
from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object

@dataclass
class CloudFrontParticipant(AWSLib20Object):
    """CloudFrontParticipant - NetworkingContentDelivery/CloudFront"""

    alias: str
    label: str
    opt0: str | None = None


    def render(self, indent: int = 0) -> str:
        """Render as PlantUML CloudFrontParticipant macro."""
        params = [self.alias, f'"{self.label}"']
        # Add optional parameters if they have values
        for i in range(1):
            opt_val = getattr(self, f"opt{i}", None)
            if opt_val is not None:
                params.append(f'"{opt_val}"')
        return f"CloudFrontParticipant({', '.join(params)})"
