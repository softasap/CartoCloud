# inventory_shared/plantuml_builder.py
"""
PlantUML diagram generators using the new builder API.

Uses DiagramBuilder with generated awslib20 classes instead of
string concatenation for type-safe, consistent diagram generation.
"""

from typing import Dict, List

from cartocloud.builders.plantuml.builder import DiagramBuilder
from cartocloud.builders.plantuml.renderer import DiagramRenderer
from cartocloud.builders.plantuml.links import Link, LinkSpec

# Import generated awslib20 classes
from cartocloud.builders.plantuml.stdlib.awslib20.groups.vpcgroup import VPCGroup
from cartocloud.builders.plantuml.stdlib.awslib20.groups.securitygroupgroup import SecurityGroupGroup
from cartocloud.builders.plantuml.stdlib.awslib20.compute.ec2 import EC2
from cartocloud.builders.plantuml.stdlib.awslib20.containers.elasticcontainerservice import ElasticContainerService
from cartocloud.builders.plantuml.stdlib.awslib20.containers.elastickubernetesservice import ElasticKubernetesService

from .models import AccountData


def _make_safe_id(identifier: str) -> str:
    """Create a safe PlantUML alias from an AWS resource ID.

    PlantUML aliases must be valid identifiers (no hyphens, start with letter).

    Args:
        identifier: AWS resource ID (may contain hyphens)

    Returns:
        Safe identifier for PlantUML alias
    """
    return identifier.replace("-", "_")


def generate_instance_plantuml(account_data: AccountData, vpc_id: str) -> str:
    """Generate PlantUML diagram for EC2 instances in a VPC using builder API.

    Args:
        account_data: AccountData with loaded instances
        vpc_id: VPC ID to generate diagram for

    Returns:
        Complete PlantUML text as string
    """
    # Get VPC info
    vpc = account_data.vpcs.get(vpc_id)
    vpc_name = vpc.name if vpc else vpc_id
    if vpc and not vpc.name:
        vpc_name = vpc.vpc_id
    vpc_cidr = vpc.cidr_block if vpc else ""

    # Create VPC container
    safe_vpc_id = _make_safe_id(vpc_id) if vpc_id else "default"
    vpc_label = f"VPC: {vpc_name} ({vpc_cidr})"

    vpc_container = VPCGroup(
        alias=safe_vpc_id,
        label=vpc_label,
        include_path="awslib20/Groups/VPC",
    )
    vpc_container.is_container = True

    # Group instances by subnet within VPC
    subnet_groups: Dict[str, List] = {}
    for instance in account_data.instances.values():
        if instance.vpc_id == vpc_id:
            subnet_id = instance.subnet_id or "no-subnet"
            subnet_groups.setdefault(subnet_id, []).append(instance)

    # Create subnet rectangles with instances
    for subnet_id, instances in subnet_groups.items():
        subnet = account_data.subnets.get(subnet_id)
        if subnet:
            subnet_name = subnet.name or subnet.subnet_id
            subnet_cidr = subnet.cidr_block
            az = subnet.availability_zone
            # Use rectangle for subnet (visual grouping, not a stdlib object)
            # We'll render this as a comment + proper indentation
            pass  # Subnet grouping handled in instance placement
        else:
            pass

        # Create EC2 instances
        for instance in instances:
            instance_name = instance.tags.get('Name', instance.instance_id)
            safe_inst_id = _make_safe_id(instance.instance_id)

            ec2 = EC2(
                alias=safe_inst_id,
                label=instance_name,
                techn=instance.instance_type,
            )
            ec2.include_path = "awslib20/Compute/EC2"
            vpc_container.add_child(ec2)

    # Create security groups and build mapping for links
    sg_alias_map: Dict[str, str] = {}  # sg_id -> safe_alias
    for sg in account_data.security_groups.values():
        if sg.vpc_id == vpc_id:
            sg_name = sg.group_name or sg.group_id
            safe_sg_id = _make_safe_id(sg.group_id)
            sg_alias_map[sg.group_id] = safe_sg_id

            sg_obj = SecurityGroupGroup(
                alias=safe_sg_id,
                label=f"SecurityGroup: {sg_name}",
                include_path="awslib20/Groups/SecurityGroup",
            )
            sg_obj.is_container = True
            vpc_container.add_child(sg_obj)

    # Build and render diagram
    builder = DiagramBuilder(title=f"EC2 Instances in VPC {vpc_id}")
    builder.add(vpc_container)

    # Add links between instances and their security groups
    for instance in account_data.instances.values():
        if instance.vpc_id == vpc_id and instance.security_groups:
            safe_inst_id = _make_safe_id(instance.instance_id)
            for sg_id in instance.security_groups:
                if sg_id in sg_alias_map:
                    safe_sg_id = sg_alias_map[sg_id]
                    # Create link from instance to security group
                    builder.link(
                        from_ref=safe_inst_id,
                        to_ref=safe_sg_id,
                        spec=LinkSpec(line_kind="dashed", head_kind="arrow", label="uses"),
                    )

    diagram = builder.build()
    renderer = DiagramRenderer()
    return renderer.render(diagram)


def generate_ecs_plantuml(account_data: AccountData, cluster_name: str) -> str:
    """Generate PlantUML diagram for ECS cluster using builder API.

    Args:
        account_data: AccountData with loaded ECS clusters
        cluster_name: ECS cluster name

    Returns:
        Complete PlantUML text as string
    """
    cluster = account_data.ecs_clusters.get(cluster_name)
    safe_cluster = _make_safe_id(cluster_name)

    if not cluster:
        # Create placeholder
        ecs = ElasticContainerService(
            alias="placeholder",
            label="No cluster data found",
            techn="N/A",
        )
        ecs.include_path = "awslib20/Containers/ElasticContainerService"
    else:
        # Create ECS cluster
        ecs = ElasticContainerService(
            alias=safe_cluster,
            label=cluster_name,
            techn=cluster.status,
        )
        ecs.include_path = "awslib20/Containers/ElasticContainerService"

        # Add VPC context if available
        if cluster.vpc_id and cluster.vpc_id in account_data.vpcs:
            vpc = account_data.vpcs[cluster.vpc_id]
            safe_vpc_id = _make_safe_id(cluster.vpc_id)
            vpc_label = vpc.name if vpc else cluster.vpc_id
            vpc_cidr = vpc.cidr_block if vpc else ""

            vpc_container = VPCGroup(
                alias=safe_vpc_id,
                label=f"VPC: {vpc_label} ({vpc_cidr})",
                include_path="awslib20/Groups/VPC",
            )
            vpc_container.is_container = True

            # Add VPC as a separate object (relationship shown via placement)
            return _render_with_vpc(ecs, vpc_container, f"ECS Cluster: {cluster_name}")

    # Build and render diagram
    builder = DiagramBuilder(title=f"ECS Cluster: {cluster_name}")
    builder.add(ecs)

    diagram = builder.build()
    renderer = DiagramRenderer()
    return renderer.render(diagram)


def generate_eks_plantuml(account_data: AccountData, cluster_name: str) -> str:
    """Generate PlantUML diagram for EKS cluster using builder API.

    Args:
        account_data: AccountData with loaded EKS clusters
        cluster_name: EKS cluster name

    Returns:
        Complete PlantUML text as string
    """
    cluster = account_data.eks_clusters.get(cluster_name)
    safe_cluster = _make_safe_id(cluster_name)

    if not cluster:
        # Create placeholder
        eks = ElasticKubernetesService(
            alias="placeholder",
            label="No cluster data found",
            techn="N/A",
        )
        eks.include_path = "awslib20/Containers/ElasticKubernetesService"
    else:
        # Create EKS cluster
        eks = ElasticKubernetesService(
            alias=safe_cluster,
            label=cluster_name,
            techn=cluster.version,
        )
        eks.include_path = "awslib20/Containers/ElasticKubernetesService"
        eks.is_container = True

        # Add VPCs
        for vpc_id in cluster.vpc_ids:
            vpc = account_data.vpcs.get(vpc_id)
            if vpc:
                vpc_name = vpc.name if vpc else vpc_id
                safe_vpc = _make_safe_id(vpc_id)
                vpc_cidr = vpc.cidr_block if vpc else ""

                vpc_container = VPCGroup(
                    alias=safe_vpc,
                    label=f"VPC: {vpc_name} ({vpc_cidr})",
                    include_path="awslib20/Groups/VPC",
                )
                vpc_container.is_container = True
                eks.add_child(vpc_container)

    # Build and render diagram
    builder = DiagramBuilder(title=f"EKS Cluster: {cluster_name}")
    builder.add(eks)

    diagram = builder.build()
    renderer = DiagramRenderer()
    return renderer.render(diagram)


def _render_with_vpc(primary_obj, vpc_obj, title: str) -> str:
    """Render a diagram with a primary object and its VPC context.

    Args:
        primary_obj: Main ECS/EKS object
        vpc_obj: VPC container object
        title: Diagram title

    Returns:
        Complete PlantUML text as string
    """
    builder = DiagramBuilder(title=title)
    builder.add(primary_obj)
    builder.add(vpc_obj)

    diagram = builder.build()
    renderer = DiagramRenderer()
    return renderer.render(diagram)
