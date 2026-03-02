"""
BraketSimulator4 - Generated from QuantumTechnologies/BraketSimulator4
"""

from dataclasses import dataclass
from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object

@dataclass
class BraketSimulator4(AWSLib20Object):
    """BraketSimulator4 - QuantumTechnologies/BraketSimulator4"""

    alias: str
    label: str
    opt0: str | None = None


    def render(self, indent: int = 0) -> str:
        """Render as PlantUML BraketSimulator4 macro."""
        params = [self.alias, f'"{self.label}"']
        # Add optional parameters if they have values
        for i in range(1):
            opt_val = getattr(self, f"opt{i}", None)
            if opt_val is not None:
                params.append(f'"{opt_val}"')
        return f"BraketSimulator4({', '.join(params)})"
