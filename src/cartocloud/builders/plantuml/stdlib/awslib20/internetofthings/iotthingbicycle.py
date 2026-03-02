"""
IoTThingBicycle - Generated from InternetOfThings/IoTThingBicycle
"""

from dataclasses import dataclass
from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object

@dataclass
class IoTThingBicycle(AWSLib20Object):
    """IoTThingBicycle - InternetOfThings/IoTThingBicycle"""

    alias: str
    label: str
    opt0: str | None = None


    def render(self, indent: int = 0) -> str:
        """Render as PlantUML IoTThingBicycle macro."""
        params = [self.alias, f'"{self.label}"']
        # Add optional parameters if they have values
        for i in range(1):
            opt_val = getattr(self, f"opt{i}", None)
            if opt_val is not None:
                params.append(f'"{opt_val}"')
        return f"IoTThingBicycle({', '.join(params)})"
