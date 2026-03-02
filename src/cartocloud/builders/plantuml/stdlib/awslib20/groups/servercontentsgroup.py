"""
ServerContentsGroup - Generated from Groups/ServerContents
"""

from dataclasses import dataclass
from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object

@dataclass
class ServerContentsGroup(AWSLib20Object):
    """ServerContentsGroup - Groups/ServerContents"""

    alias: str
    label: str
    is_container: bool = True

    def render(self, indent: int = 0) -> str:
        """Render as PlantUML ServerContentsGroup macro."""
        prefix = "  " * indent
        params = [self.alias, f'"{self.label}"']
        # Add optional parameters if they have values
        for i in range(0):
            opt_val = getattr(self, f"opt{i}", None)
            if opt_val is not None:
                params.append(f'"{opt_val}"')
        header = f'{prefix}ServerContentsGroup({', '.join(params)})'
        if not self.children:
            # Empty container: opening brace, then closing brace on separate line
            return f"{header} {{\n{prefix}}}"
        lines = [f"{header} {{"]
        for child in self.children:
            lines.append(child.render(indent + 1))
        # Closing brace on its own line
        lines.append(f"{prefix}}}")
        return "\n".join(lines)
