"""
EC2InstanceContentsGroup - Generated from Groups/EC2InstanceContents
"""

from dataclasses import dataclass
from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object

@dataclass
class EC2InstanceContentsGroup(AWSLib20Object):
    """EC2InstanceContentsGroup - Groups/EC2InstanceContents"""

    is_container: bool = True
    include_path: str = "awslib20/Groups/EC2InstanceContents"

    def render(self, indent: int = 0) -> str:
        """Render as PlantUML EC2InstanceContentsGroup macro."""
        prefix = "  " * indent
        params = [self.alias]
        params.append(f'"{self.label}"')
        header = f'{prefix}EC2InstanceContentsGroup(' + ', '.join(params) + ')'
        if not self.children:
            # Empty container: opening brace, then closing brace on separate line
            return f'{header} {{\n{prefix}}}'
        lines = [f'{header} {{']
        for child in self.children:
            lines.append(child.render(indent + 1))
        # Closing brace on its own line
        lines.append(f'{prefix}}}')
        return "\n".join(lines)
