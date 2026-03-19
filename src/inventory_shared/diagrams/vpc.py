# inventory_shared/diagrams/vpc.py
"""
VPC overview diagram generators for PlantUML and Mermaid.

Generates comprehensive VPC diagrams showing all resources organized by subnet:
- VPC at top level
- Subnets below VPC
- DB Subnet Groups at VPC level (with links to RDS instances)
- EC2 instances, Load Balancers within subnets
- Internet Gateways, NAT Gateways, ECS/EKS clusters at VPC level
"""

from typing import Dict, Any

from cartocloud.builders.plantuml import (
    DiagramBuilder, DiagramRenderer, Note, LinkSpec
)
from cartocloud.builders.plantuml.stdlib.awslib20 import (
    VPCGroup, EC2Instance as EC2,
    PublicSubnetGroup, PrivateSubnetGroup,
    ElasticKubernetesService, ElasticContainerService,
    RDS, DocumentDB, ElastiCache, VPCInternetGateway, VPCNATGateway,
    GenericGroup, VPCElasticNetworkInterface,
)


def generate_vpc_overview_plantuml(vpc_data: Dict[str, Any]) -> str:
    """Generate PlantUML VPC overview diagram using DiagramBuilder.

    Shows VPC with subnets and all resources organized hierarchically.
    DB Subnet Groups are shown at VPC level, referencing their member subnets.

    Args:
        vpc_data: VPC overview data from load_vpc_overview_data() containing:
            - vpc_id, vpc_name, vpc_cidr, region, is_default
            - subnets: dict of subnet_id -> {instances, load_balancers}
            - db_subnet_groups: list of {name, description, subnet_ids, rds_instances}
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
    db_subnet_groups = vpc_data.get('db_subnet_groups', [])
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

    # Track subnet aliases and which DB Subnet Groups they belong to
    subnet_aliases = {}
    subnet_to_dsg = {}  # Maps subnet_id -> dsg_name
    subnet_objects = {}   # Store subnet objects to add later

    # Build mapping of subnets to DB Subnet Groups
    for dsg in db_subnet_groups:
        for subnet_id in dsg.get('subnet_ids', []):
            subnet_to_dsg[subnet_id] = dsg.get('name')

    # Create all subnet objects first
    for subnet_id, subnet_data in subnets.items():
        subnet_safe_id = _safe_id(subnet_id)
        subnet_aliases[subnet_id] = subnet_safe_id

        is_public = subnet_data.get('map_public_ip_on_launch', False)
        cidr = subnet_data.get('cidr', '')
        az = subnet_data.get('az', '')

        # Build subnet label - show subnet_id followed by CIDR
        subnet_type = "Public Subnet" if is_public else "Private Subnet"
        subnet_label = f"{subnet_type} {subnet_id}\\n{cidr}"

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

        # Add EC2 instances to subnet
        for inst in subnet_data.get('instances', []):
            inst_safe_id = _safe_id(inst['id'])
            inst_name = inst.get('name')
            if inst_name:
                inst_label = f"{inst_name}\\n{inst['id']}\\n{inst['type']}\\n{inst['state']}"
            else:
                inst_label = f"{inst['id']}\\n{inst['type']}\\n{inst['state']}"
            ec2 = EC2(alias=inst_safe_id, label=inst_label)
            subnet_group.add_child(ec2)

        # Add Load Balancers as notes
        for idx, lb in enumerate(subnet_data.get('load_balancers', [])):
            lb_name = lb.get('name') or 'unknown'
            lb_type = lb.get('type', 'unknown')
            lb_scheme = lb.get('scheme', 'unknown')
            # Include type and index to ensure unique IDs for LBs with same name
            lb_safe_id = _safe_id(f"lb_{lb_name[:15]}_{lb_type}_{idx}")
            lb_label = f"**Load Balancer**\\n{lb_name[:30]}\\n{lb_type}\\n{lb_scheme}"
            lb_note = Note(alias=lb_safe_id, label=lb_label)
            subnet_group.add_child(lb_note)

        # Store subnet object for later addition
        subnet_objects[subnet_id] = subnet_group

    # Add VPC group to builder so nested objects can be linked to
    builder.add(vpc_group)

    # Create GenericGroups for each DB Subnet Group with their member subnets
    # RDS instances will be added to VPC and linked via VPCElasticNetworkInterface
    for dsg in db_subnet_groups:
        dsg_name = dsg.get('name', 'unknown')
        dsg_safe_id = _safe_id(f"dsg_{dsg_name[:30]}")
        dsg_label = f"**DB Subnet Group**\\n{dsg_name}"

        # Create GenericGroup for this DB Subnet Group
        dsg_group = GenericGroup(alias=dsg_safe_id, label=dsg_label)

        # Create VPC Elastic Network Interface for this DB Subnet Group
        eni_safe_id = _safe_id(f"eni_{dsg_name[:20]}")
        eni_label = f"ENI\\n{dsg_name[:25]}"
        eni = VPCElasticNetworkInterface(alias=eni_safe_id, label=eni_label)
        dsg_group.add_child(eni)

        # Add member subnets to the GenericGroup and link ENI to each subnet
        for subnet_id in dsg.get('subnet_ids', []):
            if subnet_id in subnet_objects:
                subnet_group = subnet_objects[subnet_id]
                dsg_group.add_child(subnet_group)
                # Mark as added so we don't add again to VPC
                subnet_objects[subnet_id] = None

                # Create dotted link from ENI to subnet (showing ENI is in this subnet)
                spec = LinkSpec(line_kind="dotted", head_kind="none")
                builder.link(eni, subnet_group, spec)

        # Add the GenericGroup to the VPC
        vpc_group.add_child(dsg_group)

        # Add RDS/DocDB instances to VPC and link them to the ENI
        for rds in dsg.get('rds_instances', []):
            rds_safe_id = _safe_id(f"rds_{rds['db_instance_identifier']}")
            engine = rds.get('engine', '').lower()
            db_label = f"{rds['db_instance_identifier']}\\n{rds['engine']}\\n{rds['instance_class']}"

            # Use appropriate icon based on engine type
            if 'docdb' in engine or 'doc' in engine:
                db_obj = DocumentDB(alias=rds_safe_id, label=db_label)
            elif 'elasticache' in engine or 'redis' in engine or 'memcached' in engine:
                db_obj = ElastiCache(alias=rds_safe_id, label=db_label)
            else:
                # Default to RDS for postgres, mysql, aurora, etc.
                db_obj = RDS(alias=rds_safe_id, label=db_label)

            vpc_group.add_child(db_obj)

            # Create link from RDS instance to ENI
            spec = LinkSpec(line_kind="solid", head_kind="arrow")
            builder.link(db_obj, eni, spec)

    # Add remaining subnets (not in any DB Subnet Group) directly to VPC
    for subnet_id, subnet_group in subnet_objects.items():
        if subnet_group is not None:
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

    # Add Internet Gateways using VPCInternetGateway icon
    for igw in internet_gateways:
        igw_safe_id = _safe_id(f"igw_{igw['igw_id']}")
        igw_label = igw['igw_id']
        igw_obj = VPCInternetGateway(alias=igw_safe_id, label=igw_label)
        vpc_group.add_child(igw_obj)

    # Add NAT Gateways using VPCNATGateway icon
    for nat in nat_gateways:
        nat_safe_id = _safe_id(f"nat_{nat['nat_gateway_id']}")
        nat_label = nat['nat_gateway_id']
        nat_obj = VPCNATGateway(alias=nat_safe_id, label=nat_label)
        vpc_group.add_child(nat_obj)

    renderer = DiagramRenderer()
    return renderer.render(builder.build())


def generate_vpc_overview_mermaid(vpc_data: Dict[str, Any]) -> str:
    """Generate Mermaid VPC overview diagram.

    Shows VPC with subnets and all resources using Mermaid syntax.
    DB Subnet Groups are shown at VPC level with their member subnets listed.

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
    db_subnet_groups = vpc_data.get('db_subnet_groups', [])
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
    for subnet_id, subnet_data in subnets.items():
        subnet_safe_id = _safe_id(subnet_id)
        cidr = subnet_data.get('cidr', '')
        is_public = subnet_data.get('map_public_ip_on_launch', False)

        subnet_type = "Public" if is_public else "Private"
        subnet_label = f"{subnet_type}: {subnet_id}"
        if cidr:
            subnet_label += f"\\n{cidr}"

        lines.append(f"        subgraph {subnet_safe_id}[\"{subnet_label}\"]")

        # EC2 instances
        for inst in subnet_data.get('instances', []):
            inst_safe_id = _safe_id(inst['id'])
            inst_name = inst.get('name')
            if inst_name:
                inst_label = f"🖴️ {inst_name}\\n{inst['id']}\\n{inst['type']}\\n{inst['state']}"
            else:
                inst_label = f"🖴️ {inst['id']}\\n{inst['type']}\\n{inst['state']}"
            lines.append(f"            {inst_safe_id}[\"{inst_label}\"]")

        # Load Balancers
        for idx, lb in enumerate(subnet_data.get('load_balancers', [])):
            lb_name = lb.get('name') or 'unknown'
            lb_type = lb.get('type', 'unknown')
            # Include type and index to ensure unique IDs for LBs with same name
            lb_safe_id = _safe_id(f"lb_{lb_name[:15]}_{lb_type}_{idx}")
            lb_label = f"⚖️ LB\\n{lb_name[:30]}\\n{lb_type}"
            lines.append(f"            {lb_safe_id}[\"{lb_label}\"]")

        lines.append("        end")

    # DB Subnet Groups
    for dsg in db_subnet_groups:
        dsg_name = dsg.get('name', 'unknown')
        dsg_safe_id = _safe_id(f"dsg_{dsg_name[:30]}")
        lines.append(f"        {dsg_safe_id}[\"🗄️ DB Subnet Group\\n{dsg_name}\"]")

        # RDS instances in this DB subnet group
        for rds in dsg.get('rds_instances', []):
            rds_safe_id = _safe_id(f"rds_{rds['db_instance_identifier']}")
            rds_label = f"🗄️ RDS\\n{rds['db_instance_identifier']}\\n{rds['engine']}"
            lines.append(f"            {rds_safe_id}[\"{rds_label}\"]")
            # Link from DB subnet group to RDS
            lines.append(f"            {dsg_safe_id} --> {rds_safe_id}")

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
