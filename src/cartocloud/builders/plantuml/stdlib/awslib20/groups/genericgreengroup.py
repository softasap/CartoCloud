"""
GenericGreenGroup - Generated from Groups/GenericGreen
"""

from dataclasses import dataclass
from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object

@dataclass
class GenericGreenGroup(AWSLib20Object):
    """GenericGreenGroup - Groups/GenericGreen"""

    is_container: bool = True
    include_path: str = "awslib20/Groups/GenericGreen"

    def render(self, indent: int = 0) -> str:
        """Render as PlantUML GenericGreenGroup macro."""
        prefix = "  " * indent
        params = [self.alias]
        params.append(f'"{self.label}"')
        header = f'{prefix}GenericGreenGroup(' + ', '.join(params) + ')'
        if not self.children:
            # Empty container: opening brace, then closing brace on separate line
            return f'{header} {{\n{prefix}}}'
        lines = [f'{header} {{']
        for child in self.children:
            lines.append(child.render(indent + 1))
        # Closing brace on its own line
        lines.append(f'{prefix}}}')
        return "\n".join(lines)
