# inventory_shared/diagrams/vpc.py
"""
VPC diagram generators for PlantUML and Mermaid.
"""

from typing import Dict, Any

from cartocloud.builders.plantuml import DiagramBuilder, DiagramRenderer
from cartocloud.builders.plantuml.stdlib.awslib20 import (
    VPCGroup, EC2Instance as EC2, SecurityGroupGroup,
)


def generate_vpc_plantuml(vpc_dict: Dict[str, Any]) -> str:
    """Generate PlantUML VPC diagram using DiagramBuilder.

    Shows VPC with its subnets, instances, and security groups.

    Args:
        vpc_dict: Dictionary with VPC data including 'name', 'vpc_id',
                  'cidr_block', 'subnets', 'instances', 'security_groups'

    Returns:
        PlantUML diagram string
    """
    vpc_id = vpc_dict.get('vpc_id', '')
    name = vpc_dict.get('name', vpc_id)
    cidr = vpc_dict.get('cidr_block', 'No CIDR')

    builder = DiagramBuilder(title=f"VPC: {name}")
    safe_id = _safe_id(vpc_id)

    vpc_group = VPCGroup(
        alias=f"vpc_{safe_id}",
        label=f"{name}\\n{cidr}"
    )

    # Add instances
    for instance in vpc_dict.get('instances', []):
        instance_safe_id = _safe_id(instance.instance_id)
        instance_label = f"{instance.instance_id}\\n{instance.instance_type}"
        ec2 = EC2(alias=f"i_{instance_safe_id}", label=instance_label)
        vpc_group.add_child(ec2)

    # Add security groups
    for sg in vpc_dict.get('security_groups', []):
        sg_safe_id = _safe_id(sg.group_id)
        sg_group = SecurityGroupGroup(
            alias=f"sg_{sg_safe_id}",
            label=f"{sg.group_name}\\n{sg.group_id}"
        )
        vpc_group.add_child(sg_group)

    builder.add(vpc_group)
    renderer = DiagramRenderer()
    return renderer.render(builder.build())


def generate_vpc_mermaid(vpc_dict: Dict[str, Any]) -> str:
    """Generate Mermaid VPC diagram.

    Shows VPC with its subnets, instances, and security groups.

    Args:
        vpc_dict: Dictionary with VPC data

    Returns:
        Mermaid diagram string
    """
    vpc_id = vpc_dict.get('vpc_id', '')
    name = vpc_dict.get('name', vpc_id)
    cidr = vpc_dict.get('cidr_block', 'No CIDR')

    safe_id = _safe_id(vpc_id)
    lines = [
        "graph TD",
        f'    VPC["VPC: {name}\\n{cidr}"]',
    ]

    # Add subnets
    subnet_ids = []
    for subnet in vpc_dict.get('subnets', []):
        subnet_safe_id = _safe_id(subnet.subnet_id)
        subnet_name = subnet.name if subnet.name else subnet.subnet_id
        subnet_cidr = subnet.cidr_block or 'No CIDR'
        lines.append(f'    {subnet_safe_id}["Subnet: {subnet_name}\\n{subnet_cidr}"]')
        lines.append(f'    VPC --> {subnet_safe_id}')
        subnet_ids.append(subnet_safe_id)

    # Add instances
    for instance in vpc_dict.get('instances', []):
        instance_safe_id = _safe_id(instance.instance_id)
        instance_label = f"{instance.instance_id}\\n{instance.instance_type}"
        lines.append(f'    {instance_safe_id}["EC2: {instance_label}"]')

        if instance.subnet_id:
            subnet_safe_id = _safe_id(instance.subnet_id)
            if subnet_safe_id in subnet_ids:
                lines.append(f'    {subnet_safe_id} --> {instance_safe_id}')
            else:
                lines.append(f'    VPC --> {instance_safe_id}')
        else:
            lines.append(f'    VPC --> {instance_safe_id}')

    # Add security groups
    for sg in vpc_dict.get('security_groups', []):
        sg_safe_id = _safe_id(sg.group_id)
        sg_label = f"{sg.group_name}\\n{sg.group_id}"
        lines.append(f'    {sg_safe_id}["SG: {sg_label}"]')
        lines.append(f'    VPC --> {sg_safe_id}')

    return "\n".join(lines)


def _safe_id(identifier: str) -> str:
    """Convert identifier to safe PlantUML/Mermaid ID."""
    return identifier.replace('-', '_').replace('/', '_')
