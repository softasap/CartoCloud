"""
ElasticBeanstalkContainerGroup - Generated from Groups/ElasticBeanstalkContainer
"""

from dataclasses import dataclass
from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object

@dataclass
class ElasticBeanstalkContainerGroup(AWSLib20Object):
    """ElasticBeanstalkContainerGroup - Groups/ElasticBeanstalkContainer"""

    alias: str
    label: str
    is_container: bool = True

    def render(self, indent: int = 0) -> str:
        """Render as PlantUML ElasticBeanstalkContainerGroup macro."""
        prefix = "  " * indent
        header = f'{prefix}ElasticBeanstalkContainerGroup({self.alias}, "{self.label}")'
        if not self.children:
            # Empty container: opening brace, then closing brace on separate line
            return f"{header} {{\n{prefix}}}"
        lines = [f"{header} {{"]
        for child in self.children:
            lines.append(child.render(indent + 1))
        # Closing brace on its own line
        lines.append(f"{prefix}}}")
        return "\n".join(lines)
