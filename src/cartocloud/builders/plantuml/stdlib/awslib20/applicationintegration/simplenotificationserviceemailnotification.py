"""
SimpleNotificationServiceEmailNotification - Generated from ApplicationIntegration/SimpleNotificationServiceEmailNotification
"""

from dataclasses import dataclass
from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object

@dataclass
class SimpleNotificationServiceEmailNotification(AWSLib20Object):
    """SimpleNotificationServiceEmailNotification - ApplicationIntegration/SimpleNotificationServiceEmailNotification"""

    alias: str
    label: str
    opt0: str | None = None


    def render(self, indent: int = 0) -> str:
        """Render as PlantUML SimpleNotificationServiceEmailNotification macro."""
        params = [self.alias, f'"{self.label}"']
        # Add optional parameters if they have values
        for i in range(1):
            opt_val = getattr(self, f"opt{i}", None)
            if opt_val is not None:
                params.append(f'"{opt_val}"')
        return f"SimpleNotificationServiceEmailNotification({', '.join(params)})"
