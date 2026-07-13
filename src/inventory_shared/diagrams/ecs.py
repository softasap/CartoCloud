# inventory_shared/diagrams/ecs.py
"""
ECS Cluster diagram generators for PlantUML and Mermaid formats.

Generates diagrams for ECS clusters showing:
- ECS Services
- ECS Containers
- Load Balancers
- Connectivity between them
"""

from typing import Dict, Any

from ..models import ECSClusterEnhanced, ECSService, ECSContainer, AWSLoadBalancer


def _make_safe_alias(identifier: str) -> str:
    """Create a PlantUML-safe alias by replacing hyphens with underscores.

    PlantUML aliases cannot contain hyphens - they cause parsing errors.
    """
    return identifier.replace("-", "_")


def generate_ecs_cluster_plantuml(cluster_data: Dict[str, Any]) -> str:
    """Generate PlantUML diagram for ECS cluster using the PlantUML builder.

    Args:
        cluster_data: Dict with cluster, services, containers, load_balancers

    Returns:
        PlantUML diagram string
    """
    from cartocloud.builders.plantuml.builder import DiagramBuilder
    from cartocloud.builders.plantuml.renderer import DiagramRenderer
    from cartocloud.builders.plantuml.links import LinkSpec
    from cartocloud.builders.plantuml.stdlib.awslib20.containers.elasticcontainerservice import ElasticContainerService
    from cartocloud.builders.plantuml.stdlib.awslib20.networkingcontentdelivery.elasticloadbalancingapplicationloadbalancer import ElasticLoadBalancingApplicationLoadBalancer

    cluster = cluster_data.get('cluster')
    services = cluster_data.get('services', {})
    containers = cluster_data.get('containers', {})
    load_balancers = cluster_data.get('load_balancers', {})

    # Create diagram builder
    builder = DiagramBuilder(title=f"ECS Cluster: {cluster.cluster_name}")

    # Add cluster node
    cluster_node = ElasticContainerService(
        alias=_make_safe_alias(f"cluster_{cluster.cluster_name}"),
        label=cluster.cluster_name,
        techn=cluster.status
    )
    builder.add(cluster_node)

    # Add service nodes
    if services:
        for service_name, service in services.items():
            service_node = ElasticContainerService(
                alias=_make_safe_alias(f"service_{service_name}"),
                label=service_name,
                techn=service.status,
                descr=f"{service.launch_type}"
            )
            builder.add(service_node)
            spec = LinkSpec(line_kind="solid", head_kind="arrow")
            builder.link(_make_safe_alias(f"cluster_{cluster.cluster_name}"), _make_safe_alias(f"service_{service_name}"), spec)

    # Add container nodes
    if containers:
        for container_name, container in containers.items():
            container_node = ElasticContainerService(
                alias=_make_safe_alias(f"container_{container_name}"),
                label=container_name,
                techn=""
            )
            builder.add(container_node)
            spec = LinkSpec(line_kind="solid", head_kind="arrow")
            builder.link(_make_safe_alias(f"service_{container.service_name}"), _make_safe_alias(f"container_{container_name}"), spec)

    # Add load balancer nodes and links
    if containers:
        # Track which load balancers have been added to avoid duplicates
        added_lbs = set()
        for container_name, container in containers.items():
            container_lbs = container.load_balancers
            if container_lbs:
                for lb_arn in container_lbs:
                    lb = load_balancers.get(lb_arn)
                    if lb and lb.name not in added_lbs:
                        lb_node = ElasticLoadBalancingApplicationLoadBalancer(
                            alias=_make_safe_alias(f"lb_{lb.name}"),
                            label=lb.name,
                            techn=lb.lb_type,
                            descr=lb.dns_name
                        )
                        builder.add(lb_node)
                        added_lbs.add(lb.name)
                        spec = LinkSpec(line_kind="solid", head_kind="arrow")
                        builder.link(_make_safe_alias(f"container_{container_name}"), _make_safe_alias(f"lb_{lb.name}"), spec)

    # Build and render diagram using DiagramRenderer
    diagram = builder.build()
    renderer = DiagramRenderer()
    return renderer.render(diagram)


def generate_ecs_cluster_mermaid(cluster_data: Dict[str, Any]) -> str:
    """Generate Mermaid diagram for ECS cluster.

    Args:
        cluster_data: Dict with cluster, services, containers, load_balancers

    Returns:
        Mermaid diagram string
    """
    cluster = cluster_data.get('cluster')
    services = cluster_data.get('services', {})
    containers = cluster_data.get('containers', {})
    load_balancers = cluster_data.get('load_balancers', {})

    lines = []
    lines.append("graph TD")
    lines.append("")

    # Cluster node
    lines.append(f"    {_make_safe_alias('cluster')}[\"🚀 ECS Cluster: {cluster.cluster_name}\\nStatus: {cluster.status}\"]")
    lines.append("")

    # Services
    if services:
        for service_name, service in services.items():
            safe_id = _make_safe_alias(f"service_{service_name}")
            lines.append(
                f"    {safe_id}[\"📦 Service: {service_name}\\n"
                f"Desired: {service.desired_count}\\nRunning: {service.running_count}\\n"
                f"Type: {service.launch_type}\"]"
            )
            lines.append(f"    {_make_safe_alias('cluster')} --> {safe_id}")
        lines.append("")

    # Containers with load balancers
    if containers:
        for container_name, container in containers.items():
            safe_id = _make_safe_alias(f"container_{container_name}")
            lines.append(f"    {safe_id}[\"📦 Container: {container_name}\"]")
            lines.append(f"    {_make_safe_alias('cluster')} --> {safe_id}")

            # Add load balancers
            container_lbs = container.load_balancers
            if container_lbs:
                for lb_arn in container_lbs:
                    lb = load_balancers.get(lb_arn)
                    if lb:
                        safe_lb_id = _make_safe_alias(f"lb_{lb.name}")
                        lines.append(
                            f"    {safe_lb_id}[\"⚖️ Load Balancer: {lb.name}\\n"
                            f"Type: {lb.lb_type}\\nDNS: {lb.dns_name}\"]"
                        )
                        lines.append(f"    {safe_id} --> {safe_lb_id}")
        lines.append("")

    lines.append("")

    return "\n".join(lines)
