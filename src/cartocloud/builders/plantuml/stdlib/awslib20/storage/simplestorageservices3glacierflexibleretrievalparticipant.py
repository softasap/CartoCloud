"""
SimpleStorageServiceS3GlacierFlexibleRetrievalParticipant - Generated from Storage/SimpleStorageServiceS3GlacierFlexibleRetrieval
"""

from dataclasses import dataclass
from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object

@dataclass
class SimpleStorageServiceS3GlacierFlexibleRetrievalParticipant(AWSLib20Object):
    """SimpleStorageServiceS3GlacierFlexibleRetrievalParticipant - Storage/SimpleStorageServiceS3GlacierFlexibleRetrieval"""

    alias: str
    label: str
    opt0: str | None = None


    def render(self, indent: int = 0) -> str:
        """Render as PlantUML SimpleStorageServiceS3GlacierFlexibleRetrievalParticipant macro."""
        params = [self.alias, f'"{self.label}"']
        # Add optional parameters if they have values
        for i in range(1):
            opt_val = getattr(self, f"opt{i}", None)
            if opt_val is not None:
                params.append(f'"{opt_val}"')
        return f"SimpleStorageServiceS3GlacierFlexibleRetrievalParticipant({', '.join(params)})"
