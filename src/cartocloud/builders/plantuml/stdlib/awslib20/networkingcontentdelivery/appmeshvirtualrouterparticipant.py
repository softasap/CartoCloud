"""
AppMeshVirtualRouterParticipant - Generated from NetworkingContentDelivery/AppMeshVirtualRouter
"""

from dataclasses import dataclass
from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object

@dataclass
class AppMeshVirtualRouterParticipant(AWSLib20Object):
    """AppMeshVirtualRouterParticipant - NetworkingContentDelivery/AppMeshVirtualRouter"""

    techn: str = ''
    descr: str | None = None
    is_container: bool = True
    include_path: str = "awslib20/NetworkingContentDelivery/AppMeshVirtualRouter"

    def render(self, indent: int = 0) -> str:
        """Render as PlantUML AppMeshVirtualRouterParticipant macro."""
        prefix = "  " * indent
        params = [self.alias]
        params.append(f'"{self.label}"')
        value = str(getattr(self, "techn", "") or "")
        params.append(f'"{value}"' if value else '""')
        value = str(getattr(self, "descr", "") or "")
        params.append(f'"{value}"' if value else '""')
        header = f'{prefix}AppMeshVirtualRouterParticipant(' + ', '.join(params) + ')'
        if not self.children:
            # Empty container: opening brace, then closing brace on separate line
            return f'{header} {{\n{prefix}}}'
        lines = [f'{header} {{']
        for child in self.children:
            lines.append(child.render(indent + 1))
        # Closing brace on its own line
        lines.append(f'{prefix}}}')
        return "\n".join(lines)
