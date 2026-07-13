"""
ElasticLoadBalancingApplicationLoadBalancer - Generated from NetworkingContentDelivery/ElasticLoadBalancingApplicationLoadBalancer
"""

from dataclasses import dataclass
from cartocloud.builders.plantuml.stdlib.awslib20.awslib20 import AWSLib20Object

@dataclass
class ElasticLoadBalancingApplicationLoadBalancer(AWSLib20Object):
    """ElasticLoadBalancingApplicationLoadBalancer - NetworkingContentDelivery/ElasticLoadBalancingApplicationLoadBalancer

    IMPORTANT: AWS stdlib macros require empty braces {} even when no children.
    This is the standard syntax for AWS PlantUML stdlib components.
    """

    techn: str = ''
    descr: str | None = None
    is_container: bool = True  # AWS stdlib macros always use braces
    include_path: str = "awslib20/NetworkingContentDelivery/ElasticLoadBalancingApplicationLoadBalancer"

    def render(self, indent: int = 0) -> str:
        """Render as PlantUML ElasticLoadBalancingApplicationLoadBalancer macro with required braces."""
        prefix = "  " * indent
        params = [self.alias]
        params.append(f'"{self.label}"')
        value = str(getattr(self, "techn", "") or "")
        params.append(f'"{value}"' if value else '""')
        value = str(getattr(self, "descr", "") or "")
        params.append(f'"{value}"' if value else '""')
        header = f'{prefix}ElasticLoadBalancingApplicationLoadBalancer(' + ', '.join(params) + ')'

        # AWS stdlib macros ALWAYS require braces, even when empty
        if not self.children:
            # Empty container: opening brace, then closing brace on separate line
            return f'{header} {{\n{prefix}}}'

        lines = [f'{header} {{']
        for child in self.children:
            lines.append(child.render(indent + 1))
        # Closing brace on its own line
        lines.append(f'{prefix}}}')
        return "\n".join(lines)
