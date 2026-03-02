"""
ApplicationDiscoveryServiceMigrationEvaluatorCollectorParticipant - Generated from MigrationModernization/ApplicationDiscoveryServiceMigrationEvaluatorCollector
"""

from dataclasses import dataclass
from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object

@dataclass
class ApplicationDiscoveryServiceMigrationEvaluatorCollectorParticipant(AWSLib20Object):
    """ApplicationDiscoveryServiceMigrationEvaluatorCollectorParticipant - MigrationModernization/ApplicationDiscoveryServiceMigrationEvaluatorCollector"""

    alias: str
    label: str
    opt0: str | None = None
    is_container: bool = True

    def render(self, indent: int = 0) -> str:
        """Render as PlantUML ApplicationDiscoveryServiceMigrationEvaluatorCollectorParticipant macro."""
        prefix = "  " * indent
        params = [self.alias, f'"{self.label}"']
        # Add optional parameters if they have values
        for i in range(1):
            opt_val = getattr(self, f"opt{i}", None)
            if opt_val is not None:
                params.append(f'"{opt_val}"')
        header = f'{prefix}ApplicationDiscoveryServiceMigrationEvaluatorCollectorParticipant({', '.join(params)})'
        if not self.children:
            # Empty container: opening brace, then closing brace on separate line
            return f"{header} {{\n{prefix}}}"
        lines = [f"{header} {{"]
        for child in self.children:
            lines.append(child.render(indent + 1))
        # Closing brace on its own line
        lines.append(f"{prefix}}}")
        return "\n".join(lines)
