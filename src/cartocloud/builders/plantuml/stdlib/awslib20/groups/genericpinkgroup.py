"""
GenericPinkGroup - Generated from Groups/GenericPink
"""

from dataclasses import dataclass
from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object

@dataclass
class GenericPinkGroup(AWSLib20Object):
    """GenericPinkGroup - Groups/GenericPink"""

    alias: str
    label: str
    is_container: bool = True

    def render(self, indent: int = 0) -> str:
        """Render as PlantUML GenericPinkGroup macro."""
        prefix = "  " * indent
        header = f'{prefix}GenericPinkGroup({self.alias}, "{self.label}")'
        if not self.children:
            # Empty container: opening brace, then closing brace on separate line
            return f"{header} {{\n{prefix}}}"
        lines = [f"{header} {{"]
        for child in self.children:
            lines.append(child.render(indent + 1))
        # Closing brace on its own line
        lines.append(f"{prefix}}}")
        return "\n".join(lines)
