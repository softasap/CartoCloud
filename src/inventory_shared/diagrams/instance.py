# inventory_shared/diagrams/instance.py
"""
Instance connectivity diagram generators for PlantUML and Mermaid.
"""

from typing import Dict, Any

from cartocloud.builders.plantuml import (
    DiagramBuilder, DiagramRenderer, Note, LinkSpec
)
from cartocloud.builders.plantuml.stdlib.awslib20 import (
    VPCGroup, EC2Instance as EC2, SecurityGroupGroup,
    PublicSubnetGroup, PrivateSubnetGroup,
)
from cartocloud.builders.plantuml.links import Link


def generate_instance_plantuml(instance_dict: Dict[str, Any]) -> str:
    """Generate PlantUML instance connectivity diagram using DiagramBuilder.

    Shows VPC, subnet (as container), instance, security groups, instance profile, and tags.

    Args:
        instance_dict: Dictionary with 'instance', 'vpc', 'subnet', 'security_groups',
                      'neo4j_details' (optional, with subnet, vpc, instance_profile,
                      iam_role, tags, key_pair_name, private_ip, map_public_ip_on_launch)

    Returns:
        PlantUML diagram string
    """
    instance = instance_dict['instance']
    vpc = instance_dict.get('vpc')
    subnet = instance_dict.get('subnet')
    security_groups = instance_dict.get('security_groups', [])
    neo4j_details: Dict[str, Any] = instance_dict.get('neo4j_details', {})

    # Get VPC info from CloudMapper or Neo4j
    vpc_id = vpc.vpc_id if vpc else neo4j_details.get('vpc_id')
    vpc_cidr = vpc.cidr_block if vpc else neo4j_details.get('vpc_cidr')
    vpc_name = vpc.name if vpc and vpc.name else vpc_id

    # Get subnet ID and determine if public/private
    subnet_id = None
    subnet_name = None
    is_public_subnet = False

    if subnet:
        subnet_id = subnet.subnet_id
        is_public_subnet = subnet.map_public_ip_on_launch
        # Prefer subnet name from object, fall back to neo4j_details
        subnet_name = subnet.name if hasattr(subnet, 'name') else neo4j_details.get('subnet_name')
    elif neo4j_details.get('subnet_id'):
        subnet_id = neo4j_details.get('subnet_id')
        is_public_subnet = neo4j_details.get('map_public_ip_on_launch', False)
        subnet_name = neo4j_details.get('subnet_name')

    if not vpc_id:
        # Minimal diagram if VPC not found
        builder = DiagramBuilder(title=f"Instance: {instance.instance_id}")
        instance_safe_id = _safe_id(instance.instance_id)
        instance_label = f"{instance.instance_id}\\n{instance.instance_type}"
        ec2 = EC2(alias=f"i_{instance_safe_id}", label=instance_label)
        builder.add(ec2)
        renderer = DiagramRenderer()
        return renderer.render(builder.build())

    # Build VPC container
    vpc_safe_id = _safe_id(vpc_id)
    builder = DiagramBuilder(title=f"Instance: {instance.instance_id}")

    vpc_group = VPCGroup(
        alias=f"vpc_{vpc_safe_id}",
        label=f"{vpc_name} {vpc_cidr}"
    )

    # Build instance label
    instance_safe_id = _safe_id(instance.instance_id)
    instance_label = f"{instance.instance_id}\\n{instance.instance_type}\\n{instance.state}"

    # Create EC2 instance
    ec2 = EC2(alias=f"i_{instance_safe_id}", label=instance_label)

    # Add subnet container with instance inside
    if subnet_id:
        # Use actual subnet ID for alias (replace - with _)
        subnet_alias = _safe_id(subnet_id)

        # Build label: "Public/Private Subnet <name>" or "Public/Private Subnet <subnet_id>"
        subnet_type = "Public Subnet" if is_public_subnet else "Private Subnet"
        display_name = subnet_name if subnet_name else subnet_id
        subnet_label = f"{subnet_type} {display_name}"

        if is_public_subnet:
            subnet_group = PublicSubnetGroup(
                alias=subnet_alias,
                label=subnet_label
            )
        else:
            subnet_group = PrivateSubnetGroup(
                alias=subnet_alias,
                label=subnet_label
            )

        subnet_group.add_child(ec2)
        vpc_group.add_child(subnet_group)
    else:
        # No subnet info, add instance directly to VPC
        vpc_group.add_child(ec2)

    # Add security groups at VPC level (not inside subnet)
    sg_refs = []
    for sg in security_groups:
        sg_safe_id = _safe_id(sg.group_id)
        sg_label = f"{sg.group_name}\\n{sg.group_id}"
        sg_group = SecurityGroupGroup(
            alias=f"sg_{sg_safe_id}",
            label=sg_label
        )
        vpc_group.add_child(sg_group)
        sg_refs.append(sg_group)

    builder.add(vpc_group)

    # Add links from instance to security groups
    for sg_ref in sg_refs:
        spec = LinkSpec(line_kind="solid", head_kind="arrow")
        builder.link(ec2, sg_ref, spec)

    # Add note with IAM role, key pair, private IP if available
    note_parts = []
    if neo4j_details.get('iam_role_name'):
        note_parts.append(f"IAM Role: {neo4j_details['iam_role_name']}")
    elif neo4j_details.get('instance_profile_name'):
        note_parts.append(f"Instance Profile: {neo4j_details['instance_profile_name']}")

    if neo4j_details.get('private_ip'):
        note_parts.append(f"Private IP: {neo4j_details['private_ip']}")

    if note_parts:
        note_label = "\\n".join(note_parts)
        instance_note = Note(
            alias=f"info_{instance_safe_id}",
            label=note_label
        )
        builder.add(instance_note)
        # Create dotted link from instance to info note
        spec = LinkSpec(line_kind="dotted")
        builder.link(ec2, instance_note, spec)

    # Add note with tags if available
    tags = neo4j_details.get('tags', [])
    if tags:
        tag_lines = ["**Tags:**"]
        for tag in tags:
            tag_lines.append(f"{tag['key']}: {tag['value']}")
        tag_label = "\\n".join(tag_lines)
        tags_note = Note(
            alias=f"tags_{instance_safe_id}",
            label=tag_label
        )
        builder.add(tags_note)
        # Create dotted link from instance to tags note
        spec = LinkSpec(line_kind="dotted")
        builder.link(ec2, tags_note, spec)

    renderer = DiagramRenderer()
    return renderer.render(builder.build())


def generate_instance_mermaid(instance_dict: Dict[str, Any]) -> str:
    """Generate Mermaid instance connectivity diagram.

    Shows VPC, subnet, instance, security groups, IAM role, and their relationships.
    """
    instance = instance_dict['instance']
    vpc = instance_dict.get('vpc')
    subnet = instance_dict.get('subnet')
    neo4j_details: Dict[str, Any] = instance_dict.get('neo4j_details', {})
    security_groups = instance_dict.get('security_groups', [])

    vpc_id = vpc.vpc_id if vpc else neo4j_details.get('vpc_id', 'Unknown')
    lines = [
        "graph TD",
        f'    VPC["VPC: {vpc_id}"]',
    ]

    instance_safe_id = instance.instance_id.replace('-', '_').replace('/', '_')
    instance_label = f"{instance.instance_id}\\n{instance.instance_type}"
    lines.append(f'    {instance_safe_id}["EC2: {instance_label}"]')

    # Subnet
    subnet_id = None
    if subnet:
        subnet_id = subnet.subnet_id
    elif neo4j_details.get('subnet_id'):
        subnet_id = neo4j_details['subnet_id']

    if subnet_id:
        subnet_safe_id = subnet_id.replace('-', '_').replace('/', '_')
        cidr = neo4j_details.get('subnet_cidr') or (subnet.cidr_block if subnet else 'No CIDR')
        subnet_label = f"{subnet_id}\\n{cidr}"
        lines.append(f'    {subnet_safe_id}["Subnet: {subnet_label}"]')
        lines.append(f'    {subnet_safe_id} --> {instance_safe_id}')

    # Security groups
    for sg in security_groups:
        sg_safe_id = sg.group_id.replace('-', '_').replace('/', '_')
        sg_label = f"{sg.group_name}\\n{sg.group_id}"
        lines.append(f'    {sg_safe_id}["SG: {sg_label}"]')
        lines.append(f'    {sg_safe_id} -.-> {instance_safe_id}')

    # IAM role note
    if neo4j_details.get('iam_role_name'):
        lines.append(f'    Role["IAM: {neo4j_details["iam_role_name"]}"]')
        lines.append(f'    Role -.-> {instance_safe_id}')

    # Tags note
    tags = neo4j_details.get('tags', [])
    if tags:
        tag_text = "\\n".join([f"{t['key']}: {t['value']}" for t in tags[:3]])
        if len(tags) > 3:
            tag_text += f"\\n+{len(tags)-3} more"
        lines.append(f'    Tags["{tag_text}"]')
        lines.append(f'    Tags -.-> {instance_safe_id}')

    return "\n".join(lines)


def _safe_id(identifier: str) -> str:
    """Convert identifier to safe PlantUML/Mermaid ID."""
    return identifier.replace('-', '_').replace('/', '_')
