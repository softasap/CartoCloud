"""
ElasticContainerServiceCopilotCLIParticipant - Generated from Containers/ElasticContainerServiceCopilotCLI
"""

from dataclasses import dataclass
from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object

@dataclass
class ElasticContainerServiceCopilotCLIParticipant(AWSLib20Object):
    """ElasticContainerServiceCopilotCLIParticipant - Containers/ElasticContainerServiceCopilotCLI"""

    techn: str = ''
    descr: str | None = None
    is_container: bool = True
    include_path: str = "awslib20/Containers/ElasticContainerServiceCopilotCLI"

    def render(self, indent: int = 0) -> str:
        """Render as PlantUML ElasticContainerServiceCopilotCLIParticipant macro."""
        prefix = "  " * indent
        params = [self.alias]
        params.append(f'"{self.label}"')
        value = str(getattr(self, "techn", "") or "")
        params.append(f'"{value}"' if value else '""')
        value = str(getattr(self, "descr", "") or "")
        params.append(f'"{value}"' if value else '""')
        header = f'{prefix}ElasticContainerServiceCopilotCLIParticipant(' + ', '.join(params) + ')'
        if not self.children:
            # Empty container: opening brace, then closing brace on separate line
            return f'{header} {{\n{prefix}}}'
        lines = [f'{header} {{']
        for child in self.children:
            lines.append(child.render(indent + 1))
        # Closing brace on its own line
        lines.append(f'{prefix}}}')
        return "\n".join(lines)
