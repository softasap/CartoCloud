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
    desired_count: int = 0
    launch_type: str = "EC2"
    subnets: List[str] = field(default_factory=list)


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
