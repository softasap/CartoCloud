# inventory_shared/diagram_generators.py
"""
Diagram generators for PlantUML and Mermaid formats.

Generates AWS infrastructure diagrams using PlantUML with AWS Stdlib
and Mermaid for GitHub-friendly rendering.

PlantUML generators now use the builder API for type-safe, consistent output.
"""

from typing import Dict, List

from .models import AccountData, EC2Instance

# Import builder-based PlantUML generators (replaces string concatenation approach)
from .plantuml_builder import (
    generate_instance_plantuml,
    generate_ecs_plantuml,
    generate_eks_plantuml,
)

# Re-export for backward compatibility
__all__ = [
    "generate_instance_plantuml",
    "generate_ecs_plantuml",
    "generate_eks_plantuml",
    "generate_instance_mermaid",
    "generate_ecs_mermaid",
    "generate_eks_mermaid",
    "group_instances_by_vpc",
]


def group_instances_by_vpc(account_data: AccountData) -> Dict[str, List[EC2Instance]]:
    """Group instances by their VPC ID.

    Args:
        account_data: AccountData with loaded instances

    Returns:
        Dict mapping VPC ID to list of instances in that VPC
    """
    vpc_groups = {}
    for instance in account_data.instances.values():
        vpc_id = instance.vpc_id or "default"
        vpc_groups.setdefault(vpc_id, []).append(instance)
    return vpc_groups


def generate_instance_mermaid(account_data: AccountData, vpc_id: str) -> str:
    """Generate Mermaid diagram for EC2 instances in a VPC.

    Uses subgraphs for VPC boundaries and native Mermaid syntax.
    """
    lines = ["graph TB"]
    lines.append("")

    # Get VPC info
    vpc = account_data.vpcs.get(vpc_id)
    vpc_name = vpc.name if vpc else vpc_id
    vpc_cidr = vpc.cidr_block if vpc else ""

    # Create safe identifiers for Mermaid
    safe_vpc_id = vpc_id.replace("-", "_") if vpc_id else "default"

    # Start VPC subgraph
    lines.append(f"    subgraph {safe_vpc_id}[\"VPC: {vpc_name} ({vpc_cidr})\"]")

    # Group instances by subnet
    subnet_groups: Dict[str, List[EC2Instance]] = {}
    for instance in account_data.instances.values():
        if instance.vpc_id == vpc_id:
            subnet_id = instance.subnet_id or "no-subnet"
            subnet_groups.setdefault(subnet_id, []).append(instance)

    # Draw each subnet with its instances
    for subnet_id, instances in subnet_groups.items():
        subnet = account_data.subnets.get(subnet_id)
        if subnet:
            subnet_name = subnet.name or subnet.subnet_id
            safe_subnet_id = subnet_id.replace("-", "_")
            lines.append(f"        subgraph {safe_subnet_id}[\"Subnet: {subnet_name}\"]")
        else:
            lines.append(f"        subgraph {subnet_id}[\"Subnet: {subnet_id}\"]")

        # Draw instances
        for instance in instances:
            instance_name = instance.tags.get('Name', instance.instance_id)
            safe_inst_id = instance.instance_id.replace("-", "_")
            icon = "🖴️" if instance.state == "running" else "⚫"
            lines.append(f"            {safe_inst_id}[\"{icon} {instance_name}\\n{instance.instance_type}\\n{instance.state}\"]")

        lines.append("        end")

    # Draw security groups (simplified)
    for sg in account_data.security_groups.values():
        if sg.vpc_id == vpc_id:
            safe_sg_id = sg.group_id.replace("-", "_")
            sg_name = sg.group_name or sg.group_id
            lines.append(f"        sg_{safe_sg_id}[\"🔒 {sg_name}\"]")

    lines.append("    end")
    lines.append("")

    # Draw connections (instance to security groups)
    for instance in account_data.instances.values():
        if instance.vpc_id == vpc_id:
            safe_inst_id = instance.instance_id.replace("-", "_")
            for sg_id in instance.security_groups:
                if sg_id in account_data.security_groups:
                    safe_sg_id = sg_id.replace("-", "_")
                    lines.append(f"    {safe_inst_id} -.->|member| sg_{safe_sg_id}")

    lines.append("")
    return "\n".join(lines)


def generate_ecs_mermaid(account_data: AccountData, cluster_name: str) -> str:
    """Generate Mermaid diagram for ECS cluster."""
    lines = ["graph TD"]
    lines.append("")
    safe_cluster = cluster_name.replace("-", "_")

    cluster = account_data.ecs_clusters.get(cluster_name)
    if cluster:
        lines.append(f"    {safe_cluster}[\"🚀 ECS Cluster: {cluster_name}\\nStatus: {cluster.status}\"]")
        if cluster.vpc_id:
            safe_vpc = cluster.vpc_id.replace("-", "_")
            vpc = account_data.vpcs.get(cluster.vpc_id)
            vpc_label = vpc.name if vpc else cluster.vpc_id
            lines.append(f"    {safe_vpc}[\"VPC: {vpc_label}\"]")
            lines.append(f"    {safe_cluster} --> {safe_vpc}")

    lines.append("")
    return "\n".join(lines)


def generate_eks_mermaid(account_data: AccountData, cluster_name: str) -> str:
    """Generate Mermaid diagram for EKS cluster."""
    lines = ["graph TD"]
    lines.append("")
    safe_cluster = cluster_name.replace("-", "_")

    cluster = account_data.eks_clusters.get(cluster_name)
    if cluster:
        lines.append(f"    {safe_cluster}[\"☸️ EKS Cluster: {cluster_name}\\nVersion: {cluster.version}\"]")
        lines.append(f"    {safe_cluster}_endpoint[\"{cluster.endpoint}\"]")
        lines.append(f"    {safe_cluster} --> {safe_cluster}_endpoint")

        # Show VPCs
        for vpc_id in cluster.vpc_ids:
            safe_vpc = vpc_id.replace("-", "_")
            vpc = account_data.vpcs.get(vpc_id)
            vpc_label = vpc.name if vpc else vpc_id
            lines.append(f"    {safe_vpc}[\"VPC: {vpc_label}\"]")
            lines.append(f"    {safe_cluster} --> {safe_vpc}")

    lines.append("")
    return "\n".join(lines)
