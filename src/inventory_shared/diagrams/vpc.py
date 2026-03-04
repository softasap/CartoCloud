# inventory_shared/diagrams/vpc.py
"""
VPC overview diagram generators for PlantUML and Mermaid.

Generates comprehensive VPC diagrams showing all resources organized by subnet:
- VPC at top level
- Subnets below VPC
- EC2 instances, RDS, ElastiCache, Load Balancers within subnets
- Internet Gateways, NAT Gateways, ECS/EKS clusters at VPC level
"""

from typing import Dict, Any

from cartocloud.builders.plantuml import (
    DiagramBuilder, DiagramRenderer, Note
)
from cartocloud.builders.plantuml.stdlib.awslib20 import (
    VPCGroup, EC2Instance as EC2,
    PublicSubnetGroup, PrivateSubnetGroup,
    ElasticKubernetesService, ElasticContainerService,
)


def generate_vpc_overview_plantuml(vpc_data: Dict[str, Any]) -> str:
    """Generate PlantUML VPC overview diagram using DiagramBuilder.

    Shows VPC with subnets and all resources organized hierarchically.

    Args:
        vpc_data: VPC overview data from load_vpc_overview_data() containing:
            - vpc_id, vpc_name, vpc_cidr, region, is_default
            - subnets: dict of subnet_id -> {instances, rds, elasticache, load_balancers}
            - internet_gateways: list of {igw_id}
            - nat_gateways: list of {nat_gateway_id, subnet_id}
            - eks_clusters: list of {name, arn}
            - ecs_clusters: list of {name, arn}

    Returns:
        PlantUML diagram string
    """
    vpc_id = vpc_data['vpc_id']
    vpc_name = vpc_data.get('vpc_name', vpc_id)
    vpc_cidr = vpc_data.get('vpc_cidr', '')
    region = vpc_data.get('region', '')
    subnets = vpc_data.get('subnets', {})
    internet_gateways = vpc_data.get('internet_gateways', [])
    nat_gateways = vpc_data.get('nat_gateways', [])
    eks_clusters = vpc_data.get('eks_clusters', [])
    ecs_clusters = vpc_data.get('ecs_clusters', [])

    # Build safe IDs
    vpc_safe_id = _safe_id(vpc_id)

    # Build VPC label
    if region:
        vpc_label = f"{vpc_name}\\n{vpc_cidr}\\n{region}"
    else:
        vpc_label = f"{vpc_name}\\n{vpc_cidr}"

    builder = DiagramBuilder(title=f"VPC Overview: {vpc_name}")

    # Create VPC container
    vpc_group = VPCGroup(
        alias=f"vpc_{vpc_safe_id}",
        label=vpc_label
    )

    # Create subnets with their resources
    for subnet_id, subnet_data in subnets.items():
        subnet_safe_id = _safe_id(subnet_id)
        is_public = subnet_data.get('map_public_ip_on_launch', False)
        subnet_name = subnet_data.get('subnet_name') or subnet_id
        cidr = subnet_data.get('cidr', '')

        # Build subnet label
        subnet_type = "Public Subnet" if is_public else "Private Subnet"
        subnet_label = f"{subnet_type} {subnet_name}\\n{cidr}"

        # Create subnet container
        if is_public:
            subnet_group = PublicSubnetGroup(
                alias=subnet_safe_id,
                label=subnet_label
            )
        else:
            subnet_group = PrivateSubnetGroup(
                alias=subnet_safe_id,
                label=subnet_label
            )

        # Add EC2 instances
        for inst in subnet_data.get('instances', []):
            inst_safe_id = _safe_id(inst['id'])
            inst_label = f"{inst['id']}\\n{inst['type']}\\n{inst['state']}"
            ec2 = EC2(alias=inst_safe_id, label=inst_label)
            subnet_group.add_child(ec2)

        # Add RDS instances as notes (no dedicated awslib20 icon)
        for rds in subnet_data.get('rds', []):
            rds_safe_id = _safe_id(f"rds_{rds['db_instance_identifier']}")
            rds_label = f"**RDS**\\n{rds['db_instance_identifier']}\\n{rds['engine']}\\n{rds['instance_class']}"
            rds_note = Note(alias=rds_safe_id, label=rds_label)
            subnet_group.add_child(rds_note)

        # Add ElastiCache as notes
        for cache in subnet_data.get('elasticache', []):
            cache_safe_id = _safe_id(f"cache_{cache['cluster_id']}")
            cache_label = f"**ElastiCache**\\n{cache['cluster_id']}\\n{cache['engine']}\\n{cache['node_type']}"
            cache_note = Note(alias=cache_safe_id, label=cache_label)
            subnet_group.add_child(cache_note)

        # Add Load Balancers as notes
        for lb in subnet_data.get('load_balancers', []):
            lb_name = lb.get('name') or 'unknown'
            lb_safe_id = _safe_id(f"lb_{lb_name[:20]}")
            lb_type = lb.get('type', 'unknown')
            lb_scheme = lb.get('scheme', 'unknown')
            lb_label = f"**Load Balancer**\\n{lb_name[:30]}\\n{lb_type}\\n{lb_scheme}"
            lb_note = Note(alias=lb_safe_id, label=lb_label)
            subnet_group.add_child(lb_note)

        vpc_group.add_child(subnet_group)

    # Add EKS clusters at VPC level
    for eks in eks_clusters:
        eks_safe_id = _safe_id(f"eks_{eks['name']}")
        eks_label = f"EKS\\n{eks['name']}"
        eks_obj = ElasticKubernetesService(alias=eks_safe_id, label=eks_label)
        vpc_group.add_child(eks_obj)

    # Add ECS clusters at VPC level
    for ecs in ecs_clusters:
        ecs_safe_id = _safe_id(f"ecs_{ecs['name']}")
        ecs_label = f"ECS\\n{ecs['name']}"
        ecs_obj = ElasticContainerService(alias=ecs_safe_id, label=ecs_label)
        vpc_group.add_child(ecs_obj)

    # Add Internet Gateways as notes
    for igw in internet_gateways:
        igw_safe_id = _safe_id(f"igw_{igw['igw_id']}")
        igw_label = f"**Internet Gateway**\\n{igw['igw_id']}"
        igw_note = Note(alias=igw_safe_id, label=igw_label)
        vpc_group.add_child(igw_note)

    # Add NAT Gateways as notes
    for nat in nat_gateways:
        nat_safe_id = _safe_id(f"nat_{nat['nat_gateway_id']}")
        nat_label = f"**NAT Gateway**\\n{nat['nat_gateway_id']}"
        nat_note = Note(alias=nat_safe_id, label=nat_label)
        vpc_group.add_child(nat_note)

    builder.add(vpc_group)

    renderer = DiagramRenderer()
    return renderer.render(builder.build())


def generate_vpc_overview_mermaid(vpc_data: Dict[str, Any]) -> str:
    """Generate Mermaid VPC overview diagram.

    Shows VPC with subnets and all resources using Mermaid syntax.

    Args:
        vpc_data: VPC overview data from load_vpc_overview_data()

    Returns:
        Mermaid diagram string
    """
    vpc_id = vpc_data['vpc_id']
    vpc_name = vpc_data.get('vpc_name', vpc_id)
    vpc_cidr = vpc_data.get('vpc_cidr', '')
    region = vpc_data.get('region', '')
    subnets = vpc_data.get('subnets', {})
    internet_gateways = vpc_data.get('internet_gateways', [])
    nat_gateways = vpc_data.get('nat_gateways', [])
    eks_clusters = vpc_data.get('eks_clusters', [])
    ecs_clusters = vpc_data.get('ecs_clusters', [])

    lines = ["graph TD"]
    lines.append("")

    # Safe IDs
    vpc_safe_id = _safe_id(vpc_id)

    # VPC label
    vpc_label = f"VPC: {vpc_name}"
    if vpc_cidr:
        vpc_label += f" ({vpc_cidr})"
    if region:
        vpc_label += f"\\n{region}"

    # Start VPC subgraph
    lines.append(f"    subgraph {vpc_safe_id}[\"{vpc_label}\"]")

    # Subnets
    subnet_counter = 0
    for subnet_id, subnet_data in subnets.items():
        subnet_safe_id = _safe_id(subnet_id)
        subnet_name = subnet_data.get('subnet_name') or subnet_id
        cidr = subnet_data.get('cidr', '')
        is_public = subnet_data.get('map_public_ip_on_launch', False)

        subnet_type = "Public" if is_public else "Private"
        subnet_label = f"{subnet_type}: {subnet_name}"
        if cidr:
            subnet_label += f"\\n{cidr}"

        lines.append(f"        subgraph {subnet_safe_id}[\"{subnet_label}\"]")

        # EC2 instances
        for inst in subnet_data.get('instances', []):
            inst_safe_id = _safe_id(inst['id'])
            inst_label = f"🖴️ {inst['id']}\\n{inst['type']}\\n{inst['state']}"
            lines.append(f"            {inst_safe_id}[\"{inst_label}\"]")

        # RDS instances
        for rds in subnet_data.get('rds', []):
            rds_safe_id = _safe_id(f"rds_{rds['db_instance_identifier']}")
            rds_label = f"🗄️ RDS\\n{rds['db_instance_identifier']}\\n{rds['engine']}"
            lines.append(f"            {rds_safe_id}[\"{rds_label}\"]")

        # ElastiCache
        for cache in subnet_data.get('elasticache', []):
            cache_safe_id = _safe_id(f"cache_{cache['cluster_id']}")
            cache_label = f"⚡ ElastiCache\\n{cache['cluster_id']}\\n{cache['engine']}"
            lines.append(f"            {cache_safe_id}[\"{cache_label}\"]")

        # Load Balancers
        for lb in subnet_data.get('load_balancers', []):
            lb_name = lb.get('name') or 'unknown'
            lb_safe_id = _safe_id(f"lb_{lb_name[:20]}")
            lb_type = lb.get('type', 'unknown')
            lb_label = f"⚖️ LB\\n{lb_name[:30]}\\n{lb_type}"
            lines.append(f"            {lb_safe_id}[\"{lb_label}\"]")

        lines.append("        end")
        subnet_counter += 1

    # VPC-level resources
    for eks in eks_clusters:
        eks_safe_id = _safe_id(f"eks_{eks['name']}")
        lines.append(f"        {eks_safe_id}[\"☸️ EKS: {eks['name']}\"]")

    for ecs in ecs_clusters:
        ecs_safe_id = _safe_id(f"ecs_{ecs['name']}")
        lines.append(f"        {ecs_safe_id}[\"🚀 ECS: {ecs['name']}\"]")

    for igw in internet_gateways:
        igw_safe_id = _safe_id(f"igw_{igw['igw_id']}")
        lines.append(f"        {igw_safe_id}[\"🌐 IGW: {igw['igw_id']}\"]")

    for nat in nat_gateways:
        nat_safe_id = _safe_id(f"nat_{nat['nat_gateway_id']}")
        lines.append(f"        {nat_safe_id}[\"🚪 NAT: {nat['nat_gateway_id']}\"]")

    lines.append("    end")
    lines.append("")

    return "\n".join(lines)


# Backward compatibility - old function names
def generate_vpc_plantuml(vpc_dict: Dict[str, Any]) -> str:
    """Legacy VPC diagram generator. Use generate_vpc_overview_plantuml instead."""
    return generate_vpc_overview_plantuml({
        'vpc_id': vpc_dict.get('vpc_id', ''),
        'vpc_name': vpc_dict.get('name', ''),
        'vpc_cidr': vpc_dict.get('cidr_block', ''),
        'region': '',
        'is_default': False,
        'subnets': {},
        'internet_gateways': [],
        'nat_gateways': [],
        'eks_clusters': [],
        'ecs_clusters': [],
    })


def generate_vpc_mermaid(vpc_dict: Dict[str, Any]) -> str:
    """Legacy VPC diagram generator. Use generate_vpc_overview_mermaid instead."""
    return generate_vpc_overview_mermaid({
        'vpc_id': vpc_dict.get('vpc_id', ''),
        'vpc_name': vpc_dict.get('name', ''),
        'vpc_cidr': vpc_dict.get('cidr_block', ''),
        'region': '',
        'is_default': False,
        'subnets': {},
        'internet_gateways': [],
        'nat_gateways': [],
        'eks_clusters': [],
        'ecs_clusters': [],
    })


def _safe_id(identifier: str) -> str:
    """Convert identifier to safe PlantUML/Mermaid ID."""
    return identifier.replace('-', '_').replace('/', '_')
