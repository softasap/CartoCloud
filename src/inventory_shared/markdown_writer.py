# inventory_shared/markdown_writer.py
"""
Markdown documentation writer.

Generates markdown files with embedded diagrams and resource attribute tables.
"""

from pathlib import Path

from .models import AccountData


def write_instance_documentation(
    account_data: AccountData,
    vpc_id: str,
    output_dir: Path,
    format_type: str = "both",
    neo4j_connected: bool = False,
) -> str:
    """Generate markdown documentation for EC2 instances in a VPC.

    Includes diagram embed code and resource attribute tables.
    """
    lines = []
    vpc = account_data.vpcs.get(vpc_id)
    vpc_name = vpc.name if vpc else vpc_id
    vpc_cidr = vpc.cidr_block if vpc else ""

    # Title
    lines.append(f"# EC2 Instances: {vpc_name}")
    lines.append("")
    lines.append(f"**VPC ID**: `{vpc_id}`  ")
    lines.append(f"**CIDR Block**: `{vpc_cidr}`  ")
    lines.append("")

    # PlantUML diagram
    if format_type in ('plantuml', 'both'):
        base_name = f"instances_{vpc_id}"
        puml_file = output_dir / f"{base_name}.puml"
        lines.append("## PlantUML Diagram")
        lines.append("")
        lines.append("```plantuml")
        if puml_file.exists():
            puml_content = puml_file.read_text()
            lines.append(puml_content.rstrip())
        else:
            lines.append(f"# PlantUML file not found: {puml_file}")
        lines.append("```")
        lines.append("")

    # Mermaid diagram
    if format_type in ('mermaid', 'both'):
        base_name = f"instances_{vpc_id}"
        mermaid_file = output_dir / f"{base_name}.mmd"
        lines.append("## Mermaid Diagram")
        lines.append("")
        lines.append("```mermaid")
        if mermaid_file.exists():
            mermaid_content = mermaid_file.read_text()
            lines.append(mermaid_content.rstrip())
        else:
            lines.append(f"# Mermaid file not found: {mermaid_file}")
        lines.append("```")
        lines.append("")

    # Instance attribute table
    lines.append("## Instance Details")
    lines.append("")
    lines.append("| Instance ID | Type | State | Private IP | Public IP | Subnet | IAM Role |")
    lines.append("|-------------|------|-------|------------|-----------|--------|----------|")

    for instance in account_data.instances.values():
        if instance.vpc_id == vpc_id:
            subnet = account_data.subnets.get(instance.subnet_id)
            subnet_name = subnet.name if subnet else instance.subnet_id or "N/A"
            lines.append(
                f"| `{instance.instance_id}` | {instance.instance_type} | "
                f"{instance.state} | {instance.private_ip or 'N/A'} | "
                f"{instance.public_ip or 'N/A'} | {subnet_name} | "
                f"{instance.iam_role or 'N/A'} |"
            )

    lines.append("")

    # Security Groups
    lines.append("## Security Groups")
    lines.append("")
    lines.append("| Group ID | Name | Description | Rules |")
    lines.append("|----------|------|-------------|-------|")

    for sg in account_data.security_groups.values():
        if sg.vpc_id == vpc_id:
            inbound_count = len(sg.inbound_rules)
            outbound_count = len(sg.outbound_rules)
            lines.append(
                f"| `{sg.group_id}` | {sg.group_name or 'N/A'} | "
                f"{sg.description or 'N/A'} | In: {inbound_count}, Out: {outbound_count} |"
            )

    lines.append("")

    # Security Group Details
    lines.append("## Security Group Rules")
    lines.append("")

    for sg in account_data.security_groups.values():
        if sg.vpc_id == vpc_id and (sg.inbound_rules or sg.outbound_rules):
            lines.append(f"### {sg.group_name or sg.group_id}")
            lines.append("")
            lines.append("**Inbound Rules:**")
            lines.append("")
            lines.append("| Protocol | Port | Source | Description |")
            lines.append("|----------|------|--------|-------------|")

            for rule in sg.inbound_rules:
                proto = rule.get('IpProtocol', 'N/A')
                from_port = rule.get('FromPort', 'N/A')
                to_port = rule.get('ToPort', 'N/A')
                port_range = f"{from_port}-{to_port}" if from_port != to_port else str(from_port or "All")

                # Check for IP ranges
                sources = []
                for ip_range in rule.get('IpRanges', []):
                    sources.append(ip_range.get('CidrIp', 'N/A'))
                for user_id in rule.get('UserIdGroupPairs', []):
                    sources.append(f"SG: {user_id.get('GroupId', 'N/A')}")

                source = ", ".join(sources) if sources else "N/A"
                lines.append(f"| {proto} | {port_range} | {source} | |")

            lines.append("")
            lines.append("**Outbound Rules:**")
            lines.append("")
            lines.append("| Protocol | Port | Destination | Description |")
            lines.append("|----------|------|-------------|-------------|")

            for rule in sg.outbound_rules:
                proto = rule.get('IpProtocol', 'N/A')
                from_port = rule.get('FromPort', 'N/A')
                to_port = rule.get('ToPort', 'N/A')
                port_range = f"{from_port}-{to_port}" if from_port != to_port else str(from_port or "All")

                sources = []
                for ip_range in rule.get('IpRanges', []):
                    sources.append(ip_range.get('CidrIp', 'N/A'))
                source = ", ".join(sources) if sources else "N/A"

                lines.append(f"| {proto} | {port_range} | {source} | |")

            lines.append("")

    # Tags
    lines.append("## Tags")
    lines.append("")
    all_tags = {}
    for instance in account_data.instances.values():
        if instance.vpc_id == vpc_id:
            for key, value in instance.tags.items():
                all_tags.setdefault(key, set()).add(value)

    if all_tags:
        lines.append("| Tag | Values |")
        lines.append("|-----|--------|")
        for key, values in sorted(all_tags.items()):
            lines.append(f"| {key} | {', '.join(sorted(values))} |")
        lines.append("")
    else:
        lines.append("No tags found.  ")
        lines.append("")

    # Connection status
    lines.append("---")
    lines.append("")
    lines.append(f"*Data sources: CloudMapper, Cartography Neo4j ({'connected' if neo4j_connected else 'disconnected'})*")
    lines.append("")

    return "\n".join(lines)


def write_ecs_documentation(
    account_data: AccountData,
    cluster_name: str,
    output_dir: Path,
    format_type: str = "both",
    neo4j_connected: bool = False,
    enhanced_cluster_data = None
) -> str:
    """Generate markdown documentation for ECS cluster.

    Args:
        account_data: Account data with basic cluster information
        cluster_name: Name of ECS cluster
        output_dir: Directory for diagram files
        format_type: Diagram format ('plantuml', 'mermaid', or 'both')
        neo4j_connected: Whether Neo4j connection is active
        enhanced_cluster_data: Optional ECSClusterEnhanced object with services, containers, and load balancers
    """
    lines = []
    cluster = account_data.ecs_clusters.get(cluster_name)

    lines.append(f"# ECS Cluster: {cluster_name}")
    lines.append("")
    lines.append(f"**Cluster ARN**: `{cluster.cluster_arn if cluster else 'N/A'}`  ")
    lines.append(f"**Status**: `{cluster.status if cluster else 'UNKNOWN'}`  ")
    lines.append("")

    # Diagrams
    if format_type in ('plantuml', 'both'):
        base_name = f"ecs_{cluster_name}"
        puml_file = output_dir / f"{base_name}.puml"
        lines.append("## PlantUML Diagram")
        lines.append("")
        lines.append("```plantuml")
        if puml_file.exists():
            puml_content = puml_file.read_text()
            lines.append(puml_content.rstrip())
        else:
            lines.append(f"# PlantUML file not found: {puml_file}")
        lines.append("```")
        lines.append("")

    if format_type in ('mermaid', 'both'):
        base_name = f"ecs_{cluster_name}"
        mermaid_file = output_dir / f"{base_name}.mmd"
        lines.append("## Mermaid Diagram")
        lines.append("")
        lines.append("```mermaid")
        if mermaid_file.exists():
            mermaid_content = mermaid_file.read_text()
            lines.append(mermaid_content.rstrip())
        else:
            lines.append(f"# Mermaid file not found: {mermaid_file}")
        lines.append("```")
        lines.append("")

    # Cluster attributes
    lines.append("## Cluster Attributes")
    lines.append("")
    lines.append("| Attribute | Value |")
    lines.append("|-----------|-------|")
    lines.append(f"| Name | {cluster_name} |")
    lines.append(f"| ARN | `{cluster.cluster_arn if cluster else 'N/A'}` |")
    lines.append(f"| Status | {cluster.status if cluster else 'UNKNOWN'} |")
    lines.append(f"| VPC | {cluster.vpc_id if cluster else 'N/A'} |")
    lines.append("")

    # Enhanced data: Services
    if enhanced_cluster_data and enhanced_cluster_data.services:
        lines.append("## ECS Services")
        lines.append("")
        lines.append("| Service Name | Desired | Running | Pending | Launch Type | Task Definition | Status | Load Balancers |")
        lines.append("|--------------|----------|----------|-----------|-------------|--------|----------------|")

        for service in enhanced_cluster_data.services.values():
            lbs = ', '.join(service.load_balancers) if service.load_balancers else 'N/A'
            lines.append(
                f"| `{service.service_name}` | {service.desired_count} | "
                f"{service.running_count} | {service.pending_count} | "
                f"{service.launch_type} | `{service.task_definition or 'N/A'}` | "
                f"{service.status} | {lbs} |"
            )
        lines.append("")

    # Enhanced data: Containers
    if enhanced_cluster_data and enhanced_cluster_data.containers:
        lines.append("## ECS Containers")
        lines.append("")
        lines.append("| Container Name | Service Name | Load Balancers |")
        lines.append("|----------------|--------------|----------------|")

        for container in enhanced_cluster_data.containers.values():
            lbs = ', '.join(container.load_balancers) if container.load_balancers else 'N/A'
            lines.append(
                f"| `{container.container_name}` | `{container.service_name}` | {lbs} |"
            )
        lines.append("")

    # Enhanced data: Load Balancers
    if enhanced_cluster_data and enhanced_cluster_data.load_balancers:
        lines.append("## Load Balancers")
        lines.append("")
        lines.append("| Load Balancer Name | Type | DNS Name | VPC ID | Subnets |")
        lines.append("|-------------------|------|----------|---------|---------|")

        for lb in enhanced_cluster_data.load_balancers.values():
            subnets = ', '.join(lb.subnet_ids) if lb.subnet_ids else 'N/A'
            lines.append(
                f"| `{lb.name}` | {lb.lb_type} | `{lb.dns_name or 'N/A'}` | "
                f"`{lb.vpc_id or 'N/A'}` | {subnets} |"
            )
        lines.append("")

    # Enhanced data: Service to Load Balancer mapping
    if enhanced_cluster_data and enhanced_cluster_data.services and enhanced_cluster_data.load_balancers:
        lines.append("## Service to Load Balancer Mapping")
        lines.append("")
        lines.append("| Service Name | Load Balancers |")
        lines.append("|--------------|----------------|")

        for service in enhanced_cluster_data.services.values():
            lbs = ', '.join(service.load_balancers) if service.load_balancers else 'None'
            lines.append(
                f"| `{service.service_name}` | {lbs} |"
            )
        lines.append("")

    lines.append("---")
    lines.append("")
    lines.append(f"*Data sources: CloudMapper, Cartography Neo4j ({'connected' if neo4j_connected else 'disconnected'})*")
    lines.append("")

    return "\n".join(lines)


    return "\n".join(lines)


def write_ecs_cluster_template(
    account_data: AccountData,
    cluster_name: str,
    output_dir: Path,
    format_type: str = "both",
    neo4j_connected: bool = False,
) -> str:
    """Generate markdown documentation for EKS cluster."""
    lines = []
    cluster = account_data.eks_clusters.get(cluster_name)

    lines.append(f"# EKS Cluster: {cluster_name}")
    lines.append("")
    lines.append(f"**Cluster ARN**: `{cluster.arn if cluster else 'N/A'}`  ")
    lines.append(f"**Version**: `{cluster.version if cluster else 'N/A'}`  ")
    lines.append("")

    # Diagrams
    if format_type in ('plantuml', 'both'):
        base_name = f"eks_{cluster_name}"
        puml_file = output_dir / f"{base_name}.puml"
        lines.append("## PlantUML Diagram")
        lines.append("")
        lines.append("```plantuml")
        if puml_file.exists():
            puml_content = puml_file.read_text()
            lines.append(puml_content.rstrip())
        else:
            lines.append(f"# PlantUML file not found: {puml_file}")
        lines.append("```")
        lines.append("")

    if format_type in ('mermaid', 'both'):
        base_name = f"eks_{cluster_name}"
        mermaid_file = output_dir / f"{base_name}.mmd"
        lines.append("## Mermaid Diagram")
        lines.append("")
        lines.append("```mermaid")
        if mermaid_file.exists():
            mermaid_content = mermaid_file.read_text()
            lines.append(mermaid_content.rstrip())
        else:
            lines.append(f"# Mermaid file not found: {mermaid_file}")
        lines.append("```")
        lines.append("")

    # Cluster attributes
    lines.append("## Cluster Attributes")
    lines.append("")
    lines.append("| Attribute | Value |")
    lines.append("|-----------|-------|")
    lines.append(f"| Name | {cluster_name} |")
    lines.append(f"| ARN | `{cluster.arn if cluster else 'N/A'}` |")
    lines.append(f"| Endpoint | {cluster.endpoint if cluster else 'N/A'} |")
    lines.append(f"| Version | {cluster.version if cluster else 'N/A'} |")
    lines.append("")

    if cluster:
        lines.append("## Network Configuration")
    lines.append("")
    lines.append("| Type | IDs |")
    lines.append("|------|-----|")
    lines.append(f"| VPCs | {', '.join(cluster.vpc_ids) if cluster.vpc_ids else 'N/A'} |")
    lines.append(f"| Subnets | {', '.join(cluster.subnet_ids) if cluster.subnet_ids else 'N/A'} |")
    lines.append(f"| Security Groups | {', '.join(cluster.security_group_ids) if cluster.security_group_ids else 'N/A'} |")
    lines.append("")

    lines.append("---")
    lines.append("")
    lines.append(f"*Data sources: CloudMapper, Cartography Neo4j ({'connected' if neo4j_connected else 'disconnected'})*")
    lines.append("")

    return "\n".join(lines)
