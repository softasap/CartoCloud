"""
DynamoDBTableParticipant - Generated from Database/DynamoDBTable
"""

from dataclasses import dataclass
from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object

@dataclass
class DynamoDBTableParticipant(AWSLib20Object):
    """DynamoDBTableParticipant - Database/DynamoDBTable"""

    alias: str
    label: str
    opt0: str | None = None


    def render(self, indent: int = 0) -> str:
        """Render as PlantUML DynamoDBTableParticipant macro."""
        params = [self.alias, f'"{self.label}"']
        # Add optional parameters if they have values
        for i in range(1):
            opt_val = getattr(self, f"opt{i}", None)
            if opt_val is not None:
                params.append(f'"{opt_val}"')
        return f"DynamoDBTableParticipant({', '.join(params)})"
