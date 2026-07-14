# inventory_shared/models.py
"""
Data models for AWS inventory documentation.

Defines dataclass models for AWS resources derived from CloudMapper JSON data
and Cartography Neo4j data.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any


@dataclass
class VPC:
    """Virtual Private Cloud model."""
    vpc_id: str
    cidr_block: str
    name: Optional[str] = None
    is_default: bool = False
    state: str = "available"


@dataclass
class Subnet:
    """Subnet model."""
    subnet_id: str
    vpc_id: str
    cidr_block: str
    availability_zone: str
    name: Optional[str] = None
    map_public_ip_on_launch: bool = False


@dataclass
class SecurityGroup:
    """Security Group model."""
    group_id: str
    group_name: str
    vpc_id: str
    description: str = ""
    inbound_rules: List[Dict[str, Any]] = field(default_factory=list)
    outbound_rules: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class EC2Instance:
    """EC2 Instance model."""
    instance_id: str
    instance_type: str
    state: str
    vpc_id: str
    subnet_id: str
    private_ip: Optional[str] = None
    public_ip: Optional[str] = None
    security_groups: List[str] = field(default_factory=list)
    iam_role: Optional[str] = None  # From Cartography
    tags: Dict[str, str] = field(default_factory=dict)


@dataclass
class ECSCluster:
    """ECS Cluster model."""
    cluster_arn: str
    cluster_name: str
    status: str = "ACTIVE"
    vpc_id: Optional[str] = None


@dataclass
class ECSService:
    """ECS Service model."""
    service_arn: str
    service_name: str
    cluster_arn: str
    cluster_name: str
    desired_count: int = 0
    running_count: int = 0
    pending_count: int = 0
    launch_type: str = "EC2"  # EC2, FARGATE
    task_definition: str = ""
    created_at: str = ""
    status: str = "ACTIVE"
    role_arn: str = ""
    region: str = ""
    load_balancers: List[str] = field(default_factory=list)  # Load balancer ARNs


@dataclass
class ECSContainer:
    """ECS Container model."""
    container_name: str
    service_name: str = ""  # Derived from parent service
    load_balancers: List[str] = field(default_factory=list)  # Load balancer ARNs


@dataclass
class EKSCluster:
    """EKS Cluster model (from Cartography Neo4j)."""
    name: str
    arn: str
    endpoint: str
    version: str
    vpc_ids: List[str] = field(default_factory=list)
    subnet_ids: List[str] = field(default_factory=list)
    security_group_ids: List[str] = field(default_factory=list)


@dataclass
class AWSAccount:
    """AWS Account within an Organization."""
    id: str
    name: str
    email: str
    joined_method: str = "CREATED"  # CREATED or INVITED
    joined_timestamp: str = ""
    status: str = "ACTIVE"  # ACTIVE or SUSPENDED
    is_master: bool = False
    arn: str = ""


@dataclass
class AWSOrganization:
    """AWS Organization with linked accounts."""
    id: str
    arn: str = ""
    master_account_id: str = ""
    master_account_email: str = ""
    accounts: List[AWSAccount] = field(default_factory=list)


@dataclass
class AWSRegion:
    """AWS region with deployed resources."""
    name: str  # e.g., "us-east-1"
    custom_resources: Dict[str, int] = field(default_factory=dict)  # Resource type -> count


@dataclass
class AWSLoadBalancer:
    """Load balancer (ELB/ALB/NLB) with registered instances."""
    arn: str
    name: str
    dns_name: str
    lb_type: str = "network"  # application, network, gateway
    vpc_id: str = ""
    subnet_ids: List[str] = field(default_factory=list)
    registered_instances: List[str] = field(default_factory=list)  # instance IDs


@dataclass
class ECSClusterEnhanced:
    """Enhanced ECS Cluster model with services, containers, and load balancers."""
    cluster_arn: str
    cluster_name: str
    status: str = "ACTIVE"
    vpc_id: Optional[str] = None
    services: Dict[str, ECSService] = field(default_factory=dict)
    containers: Dict[str, ECSContainer] = field(default_factory=dict)
    load_balancers: Dict[str, AWSLoadBalancer] = field(default_factory=dict)


@dataclass
class RouteTable:
    """Route table for VPC routing."""
    route_table_id: str
    vpc_id: str
    name: Optional[str] = None
    associations: List[str] = field(default_factory=list)  # subnet IDs
    routes: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class NATGateway:
    """NAT Gateway for outbound internet access."""
    nat_gateway_id: str
    vpc_id: str
    subnet_id: str = ""
    state: str = "available"
    public_ip: str = ""


@dataclass
class InternetGateway:
    """Internet Gateway for internet access."""
    igw_id: str
    vpc_id: str = ""
    name: Optional[str] = None


@dataclass
class RDSDatabase:
    """RDS Database instance."""
    db_instance_id: str
    db_name: str
    engine: str
    engine_version: str
    instance_type: str
    vpc_id: str
    subnet_group: str = ""
    status: str = "available"
    endpoint: str = ""
    tags: Dict[str, str] = field(default_factory=dict)


@dataclass
class ElastiCacheCluster:
    """ElastiCache (Redis/Memcached) cluster."""
    cluster_id: str
    engine: str  # redis, memcached
    engine_version: str
    node_type: str
    num_cache_nodes: int
    vpc_id: str
    subnet_group: str = ""
    status: str = "available"
    endpoint: str = ""
    tags: Dict[str, str] = field(default_factory=dict)


@dataclass
class S3Bucket:
    """S3 Bucket (account-level resource)."""
    name: str
    region: str = ""
    creation_date: str = ""
    tags: Dict[str, str] = field(default_factory=dict)


@dataclass
class ElasticIP:
    """Elastic IP address."""
    allocation_id: str
    public_ip: str
    private_ip: Optional[str] = None
    instance_id: Optional[str] = None
    network_interface_id: Optional[str] = None
    domain: str = ""  # vpc or standard
    tags: Dict[str, str] = field(default_factory=dict)


@dataclass
class CloudLoadBalancer:
    """Load Balancer from CloudMapper data."""
    arn: str
    name: str
    dns_name: str
    lb_type: str = "network"  # application, network, gateway, classic
    vpc_id: str = ""
    scheme: str = ""  # internet-facing or internal
    state: str = ""
    type: str = ""  # For ALB/NLB: network, application
    created_time: str = ""
    tags: Dict[str, str] = field(default_factory=dict)


@dataclass
class VPCContext:
    """Aggregates all resources within a VPC for network documentation.

    This is a first-class object that contains all resources deployed in a VPC,
    with their relationships already resolved.
    """
    vpc: VPC
    subnets: Dict[str, Subnet] = field(default_factory=dict)
    security_groups: Dict[str, SecurityGroup] = field(default_factory=dict)
    instances: Dict[str, EC2Instance] = field(default_factory=dict)
    ecs_clusters: Dict[str, ECSCluster] = field(default_factory=dict)
    load_balancers: Dict[str, AWSLoadBalancer] = field(default_factory=dict)
    route_tables: Dict[str, RouteTable] = field(default_factory=dict)
    nat_gateways: Dict[str, NATGateway] = field(default_factory=dict)
    internet_gateway: Optional[InternetGateway] = None
    rds_databases: Dict[str, RDSDatabase] = field(default_factory=dict)
    elasticache_clusters: Dict[str, ElastiCacheCluster] = field(default_factory=dict)

    @property
    def has_custom_resources(self) -> bool:
        """Returns True if VPC has any user-created resources."""
        if self.instances:
            return True
        if self.ecs_clusters:
            return True
        if self.load_balancers:
            return True
        if self.rds_databases:
            return True
        if self.elasticache_clusters:
            return True
        # Check for non-default security groups
        non_default_sgs = [sg for sg in self.security_groups.values()
                          if not sg.group_name.startswith('default')]
        if non_default_sgs:
            return True
        return False


@dataclass
class VPCOverview:
    """VPC overview with all resources organized by subnet.

    Used for generating comprehensive VPC overview diagrams.
    Resources are organized hierarchically: VPC > Subnet > Resources.
    """
    vpc_id: str
    vpc_name: str
    vpc_cidr: str
    region: str
    is_default: bool = False

    # Resources organized by subnet ID
    # Each subnet dict contains: instances, rds, elasticache, load_balancers
    subnets: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    # VPC-level resources (not subnet-specific)
    internet_gateways: List[Dict[str, str]] = field(default_factory=list)
    nat_gateways: List[Dict[str, str]] = field(default_factory=list)
    eks_clusters: List[Dict[str, str]] = field(default_factory=list)
    ecs_clusters: List[Dict[str, str]] = field(default_factory=list)
    db_subnet_groups: List[Dict[str, Any]] = field(default_factory=list)


@dataclass
class AccountData:
    """Container for all account data with indexed lookups."""
    account_name: str
    account_id: str
    vpcs: Dict[str, VPC] = field(default_factory=dict)
    subnets: Dict[str, Subnet] = field(default_factory=dict)
    security_groups: Dict[str, SecurityGroup] = field(default_factory=dict)
    instances: Dict[str, EC2Instance] = field(default_factory=dict)
    ecs_clusters: Dict[str, ECSCluster] = field(default_factory=dict)
    eks_clusters: Dict[str, EKSCluster] = field(default_factory=dict)

    # Indexes for efficient lookups
    subnets_by_vpc: Dict[str, List[Subnet]] = field(default_factory=dict)
    instances_by_subnet: Dict[str, List[EC2Instance]] = field(default_factory=dict)
    instances_by_vpc: Dict[str, List[EC2Instance]] = field(default_factory=dict)
    security_groups_by_vpc: Dict[str, List[SecurityGroup]] = field(default_factory=dict)
    security_groups_by_instance: Dict[str, List[SecurityGroup]] = field(default_factory=dict)

    def build_indexes(self) -> None:
        """Build lookup indexes for efficient queries."""
        # Clear existing indexes
        self.subnets_by_vpc.clear()
        self.instances_by_subnet.clear()
        self.instances_by_vpc.clear()
        self.security_groups_by_vpc.clear()
        self.security_groups_by_instance.clear()

        # Build subnets_by_vpc
        for subnet in self.subnets.values():
            self.subnets_by_vpc.setdefault(subnet.vpc_id, []).append(subnet)

        # Build instances_by_subnet and instances_by_vpc
        for instance in self.instances.values():
            if instance.subnet_id:
                self.instances_by_subnet.setdefault(instance.subnet_id, []).append(instance)
            if instance.vpc_id:
                self.instances_by_vpc.setdefault(instance.vpc_id, []).append(instance)

        # Build security_groups_by_vpc
        for sg in self.security_groups.values():
            self.security_groups_by_vpc.setdefault(sg.vpc_id, []).append(sg)

        # Build security_groups_by_instance
        for instance in self.instances.values():
            sg_list = []
            for sg_id in instance.security_groups:
                if sg_id in self.security_groups:
                    sg_list.append(self.security_groups[sg_id])
            if sg_list:
                self.security_groups_by_instance[instance.instance_id] = sg_list

# =============================================================================
# Resource Overview Data Classes
# =============================================================================

@dataclass
class ResourceOverviewNATGateway:
    """NAT Gateway in resource overview."""
    resource_id: str
    resource_name: str
    resource_size: str  # e.g., nat.t3.small
    resource_type: str = "NAT Gateway"
    subnet_id: str = ""
    vpc_id: str = ""


@dataclass
class RegionResources:
    """All resources for a single region in resource overview."""
    region: str

    instances: List["EC2Instance"] = field(default_factory=list)
    rds_instances: List["RDSDatabase"] = field(default_factory=list)
    elasticache_clusters: List["ElastiCacheCluster"] = field(default_factory=list)
    ecs_clusters: List["ECSCluster"] = field(default_factory=list)
    nat_gateways: List[ResourceOverviewNATGateway] = field(default_factory=list)
    elastic_ips: List["ElasticIP"] = field(default_factory=list)
    load_balancers: List["AWSLoadBalancer"] = field(default_factory=list)
    s3_buckets: List["S3Bucket"] = field(default_factory=list)

    @property
    def total_resources(self) -> int:
        """Return total count of resources in this region."""
        return (
            len(self.instances) + len(self.rds_instances) +
            len(self.elasticache_clusters) + len(self.ecs_clusters) +
            len(self.nat_gateways) + len(self.elastic_ips) +
            len(self.load_balancers) + len(self.s3_buckets)
        )


@dataclass
class ResourceOverview:
    """Container for resource overview data across all regions."""
    regions: List[RegionResources] = field(default_factory=list)
    neo4j_connected: bool = True


# =============================================================================
# High-level 4+1 view models (highlevel_4p1 renderer)
#
# These reuse the UNIFIED cloud models above (VPC, EC2Instance, RDSDatabase,
# AWSLoadBalancer, InternetGateway) so every scenario represents cloud objects
# with the same types. Only AutoScalingGroup (no unified model existed) and the
# EnvironmentOverview aggregator are added here.
# =============================================================================

@dataclass
class AutoScalingGroup:
    """Auto Scaling Group with its member EC2 instances (unified model)."""
    name: str
    arn: str = ""
    members: List[EC2Instance] = field(default_factory=list)


@dataclass
class EnvironmentOverview:
    """High-level 4+1 view of one Environment; aggregates unified cloud models.

    Drives both the PlantUML and Mermaid diagrams for the highlevel_4p1 renderer.
    """
    environment: str
    project: str
    region: str
    vpc: Optional[VPC] = None
    internet_gateways: List[InternetGateway] = field(default_factory=list)
    load_balancers: List[AWSLoadBalancer] = field(default_factory=list)
    autoscaling_groups: List[AutoScalingGroup] = field(default_factory=list)
    standalone_instances: List[EC2Instance] = field(default_factory=list)
    databases: List[RDSDatabase] = field(default_factory=list)
    found_counts: Dict[str, int] = field(default_factory=dict)
    notes: List[str] = field(default_factory=list)

    @property
    def is_empty(self) -> bool:
        """True if no high-level objects were found for this environment."""
        return not (
            self.vpc
            or self.internet_gateways
            or self.load_balancers
            or self.autoscaling_groups
            or self.standalone_instances
            or self.databases
        )
