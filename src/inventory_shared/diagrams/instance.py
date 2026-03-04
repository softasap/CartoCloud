# inventory_shared/diagrams/instance.py
"""
Instance connectivity diagram generators for PlantUML and Mermaid.
"""

from typing import Dict, Any

from cartocloud.builders.plantuml import DiagramBuilder, DiagramRenderer
from cartocloud.builders.plantuml.stdlib.awslib20 import (
    VPCGroup, EC2Instance as EC2, SecurityGroupGroup,
)


def generate_instance_plantuml(instance_dict: Dict[str, Any]) -> str:
    """Generate PlantUML instance connectivity diagram using DiagramBuilder.

    Shows VPC, instance, and security groups with their relationships.

    Args:
        instance_dict: Dictionary with 'instance', 'vpc', 'subnet', 'security_groups'

    Returns:
        PlantUML diagram string
    """
    instance = instance_dict['instance']
    vpc = instance_dict.get('vpc')
    security_groups = instance_dict.get('security_groups', [])

    if not vpc:
        # Minimal diagram if VPC not found
        builder = DiagramBuilder(title=f"Instance: {instance.instance_id}")
        ec2 = EC2(
            alias=f"i_{_safe_id(instance.instance_id)}",
            label=f"{instance.instance_id}\\n{instance.instance_type}"
        )
        builder.add(ec2)
        renderer = DiagramRenderer()
        return renderer.render(builder.build())

    # Build VPC container
    vpc_name = vpc.name if vpc.name else vpc.vpc_id
    vpc_cidr = vpc.cidr_block if vpc.cidr_block else "No CIDR"
    vpc_safe_id = _safe_id(vpc.vpc_id)

    builder = DiagramBuilder(title=f"Instance: {instance.instance_id}")

    vpc_group = VPCGroup(
        alias=f"vpc_{vpc_safe_id}",
        label=f"{vpc_name}\\n{vpc_cidr}"
    )

    # Add instance to VPC (PlantUML stdlib doesn't have a Subnet class)
    instance_safe_id = _safe_id(instance.instance_id)
    instance_label = f"{instance.instance_id}\\n{instance.instance_type}\\n{instance.state}"
    ec2 = EC2(alias=f"i_{instance_safe_id}", label=instance_label)
    vpc_group.add_child(ec2)

    # Add security groups
    for sg in security_groups:
        sg_safe_id = _safe_id(sg.group_id)
        sg_group = SecurityGroupGroup(
            alias=f"sg_{sg_safe_id}",
            label=f"{sg.group_name}\\n{sg.group_id}"
        )
        vpc_group.add_child(sg_group)

    builder.add(vpc_group)
    renderer = DiagramRenderer()
    return renderer.render(builder.build())


def generate_instance_mermaid(instance_dict: Dict[str, Any]) -> str:
    """Generate Mermaid instance connectivity diagram.

    Shows VPC, subnet, instance, security groups, and their relationships.
    """
    instance = instance_dict['instance']
    vpc = instance_dict.get('vpc')
    subnet = instance_dict.get('subnet')
    security_groups = instance_dict.get('security_groups', [])

    vpc_id = vpc.vpc_id if vpc else "Unknown"
    lines = [
        "graph TD",
        f'    VPC["VPC: {vpc_id}"]',
    ]

    instance_safe_id = instance.instance_id.replace('-', '_').replace('/', '_')
    instance_label = f"{instance.instance_id}\\n{instance.instance_type}"
    lines.append(f'    {instance_safe_id}["EC2: {instance_label}"]')

    if subnet:
        subnet_safe_id = subnet.subnet_id.replace('-', '_').replace('/', '_')
        cidr = subnet.cidr_block or 'No CIDR'
        subnet_label = f"{subnet.subnet_id}\\n{cidr}"
        lines.append(f'    {subnet_safe_id}["Subnet: {subnet_label}"]')
        lines.append(f'    {subnet_safe_id} --> {instance_safe_id}')

    for sg in security_groups:
        sg_safe_id = sg.group_id.replace('-', '_').replace('/', '_')
        sg_label = f"{sg.group_name}\\n{sg.group_id}"
        lines.append(f'    {sg_safe_id}["SG: {sg_label}"]')
        lines.append(f'    {sg_safe_id} -.-> {instance_safe_id}')

    return "\n".join(lines)


def _safe_id(identifier: str) -> str:
    """Convert identifier to safe PlantUML/Mermaid ID."""
    return identifier.replace('-', '_').replace('/', '_')
