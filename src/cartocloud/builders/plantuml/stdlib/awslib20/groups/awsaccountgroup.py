"""
AWSAccountGroup - Generated from Groups/AWSAccount
"""

from dataclasses import dataclass
from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object

@dataclass
class AWSAccountGroup(AWSLib20Object):
    """AWSAccountGroup - Groups/AWSAccount"""

    is_container: bool = True
    include_path: str = "awslib20/Groups/AWSAccount"

    def render(self, indent: int = 0) -> str:
        """Render as PlantUML AWSAccountGroup macro."""
        prefix = "  " * indent
        params = [self.alias]
        params.append(f'"{self.label}"')
        header = f'{prefix}AWSAccountGroup(' + ', '.join(params) + ')'
        if not self.children:
            # Empty container: opening brace, then closing brace on separate line
            return f'{header} {{\n{prefix}}}'
        lines = [f'{header} {{']
        for child in self.children:
            lines.append(child.render(indent + 1))
        # Closing brace on its own line
        lines.append(f'{prefix}}}')
        return "\n".join(lines)
