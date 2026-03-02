# inventory_shared/cloudmapper_loader.py
"""
CloudMapper JSON data loader.

Loads AWS resource data from CloudMapper's account-data directory structure.
"""

import json
import logging
from pathlib import Path
from typing import Dict, List, Optional

from .models import (
    VPC, Subnet, SecurityGroup, EC2Instance,
    ECSCluster, ECSService, AccountData
)

logger = logging.getLogger(__name__)


def _load_json_file(file_path: Path) -> Optional[dict]:
    """Load JSON file safely, returning None if file doesn't exist."""
    if not file_path.exists():
        logger.warning(f"File not found: {file_path}")
        return None
    try:
        with open(file_path, 'r') as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        logger.error(f"JSON decode error in {file_path}: {e}")
        return None


def _get_tag_value(tags: List[dict], key: str) -> Optional[str]:
    """Extract tag value from AWS tags list."""
    if not tags:
        return None
    for tag in tags:
        if tag.get('Key') == key:
            return tag.get('Value')
    return None


def load_vpcs(account_dir: Path, region: str = "us-east-1") -> Dict[str, VPC]:
    """Load VPCs from CloudMapper data."""
    vpcs = {}
    file_path = account_dir / region / "ec2-describe-vpcs.json"
    data = _load_json_file(file_path)

    if not data or 'Vpcs' not in data:
        return vpcs

    for vpc_data in data['Vpcs']:
        vpc_id = vpc_data.get('VpcId', '')
        if not vpc_id:
            continue

        # Get CIDR from primary block or association set
        cidr = vpc_data.get('CidrBlock', '')
        if not cidr and 'CidrBlockAssociationSet' in vpc_data:
            for assoc in vpc_data['CidrBlockAssociationSet']:
                if assoc.get('CidrBlockState', {}).get('State') == 'associated':
                    cidr = assoc.get('CidrBlock', '')
                    break

        vpc = VPC(
            vpc_id=vpc_id,
            cidr_block=cidr,
            name=_get_tag_value(vpc_data.get('Tags', []), 'Name'),
            is_default=vpc_data.get('IsDefault', False),
            state=vpc_data.get('State', 'available')
        )
        vpcs[vpc_id] = vpc

    logger.info(f"Loaded {len(vpcs)} VPCs from {file_path}")
    return vpcs


def load_subnets(account_dir: Path, region: str = "us-east-1") -> Dict[str, Subnet]:
    """Load subnets from CloudMapper data."""
    subnets = {}
    file_path = account_dir / region / "ec2-describe-subnets.json"
    data = _load_json_file(file_path)

    if not data or 'Subnets' not in data:
        return subnets

    for subnet_data in data['Subnets']:
        subnet_id = subnet_data.get('SubnetId', '')
        if not subnet_id:
            continue

        subnet = Subnet(
            subnet_id=subnet_id,
            vpc_id=subnet_data.get('VpcId', ''),
            cidr_block=subnet_data.get('CidrBlock', ''),
            availability_zone=subnet_data.get('AvailabilityZone', ''),
            name=_get_tag_value(subnet_data.get('Tags', []), 'Name'),
            map_public_ip_on_launch=subnet_data.get('MapPublicIpOnLaunch', False)
        )
        subnets[subnet_id] = subnet

    logger.info(f"Loaded {len(subnets)} subnets from {file_path}")
    return subnets


def load_security_groups(account_dir: Path, region: str = "us-east-1") -> Dict[str, SecurityGroup]:
    """Load security groups from CloudMapper data."""
    sgs = {}
    file_path = account_dir / region / "ec2-describe-security-groups.json"
    data = _load_json_file(file_path)

    if not data or 'SecurityGroups' not in data:
        return sgs

    for sg_data in data['SecurityGroups']:
        group_id = sg_data.get('GroupId', '')
        if not group_id:
            continue

        sg = SecurityGroup(
            group_id=group_id,
            group_name=sg_data.get('GroupName', ''),
            vpc_id=sg_data.get('VpcId', ''),
            description=sg_data.get('Description', ''),
            inbound_rules=sg_data.get('IpPermissions', []),
            outbound_rules=sg_data.get('IpPermissionsEgress', [])
        )
        sgs[group_id] = sg

    logger.info(f"Loaded {len(sgs)} security groups from {file_path}")
    return sgs


def load_instances(account_dir: Path, region: str = "us-east-1") -> Dict[str, EC2Instance]:
    """Load EC2 instances from CloudMapper data."""
    instances = {}
    file_path = account_dir / region / "ec2-describe-instances.json"
    data = _load_json_file(file_path)

    if not data or 'Reservations' not in data:
        return instances

    for reservation in data['Reservations']:
        for instance_data in reservation.get('Instances', []):
            instance_id = instance_data.get('InstanceId', '')
            if not instance_id:
                continue

            # Extract security group IDs
            sg_ids = []
            for sg in instance_data.get('SecurityGroups', []):
                sg_id = sg.get('GroupId')
                if sg_id:
                    sg_ids.append(sg_id)

            # Extract tags as dict
            tags = {}
            for tag in instance_data.get('Tags', []):
                key = tag.get('Key')
                if key:
                    tags[key] = tag.get('Value', '')

            instance = EC2Instance(
                instance_id=instance_id,
                instance_type=instance_data.get('InstanceType', ''),
                state=instance_data.get('State', {}).get('Name', 'unknown'),
                vpc_id=instance_data.get('VpcId', ''),
                subnet_id=instance_data.get('SubnetId', ''),
                private_ip=instance_data.get('PrivateIpAddress'),
                public_ip=instance_data.get('PublicIpAddress'),
                security_groups=sg_ids,
                tags=tags
            )
            instances[instance_id] = instance

    logger.info(f"Loaded {len(instances)} instances from {file_path}")
    return instances


def load_ecs_clusters(account_dir: Path, region: str = "us-east-1") -> Dict[str, ECSCluster]:
    """Load ECS clusters from CloudMapper data."""
    clusters = {}
    file_path = account_dir / region / "ecs-list-clusters.json"
    data = _load_json_file(file_path)

    if not data or 'clusterArns' not in data:
        return clusters

    for cluster_arn in data.get('clusterArns', []):
        # Extract cluster name from ARN: arn:aws:ecs:region:account:cluster/name
        parts = cluster_arn.split(':')
        if len(parts) >= 6:
            cluster_name = parts[5].split('/')[-1]
        else:
            cluster_name = cluster_arn

        cluster = ECSCluster(
            cluster_arn=cluster_arn,
            cluster_name=cluster_name,
            status="ACTIVE"
        )
        clusters[cluster_name] = cluster

    logger.info(f"Loaded {len(clusters)} ECS clusters from {file_path}")
    return clusters


def load_ecs_services(account_dir: Path, region: str = "us-east-1") -> Dict[str, ECSService]:
    """Load ECS services from CloudMapper data.

    Note: CloudMapper may not have individual service files in standard collect.
    This is a placeholder for when service data is available.
    """
    # CloudMapper's standard collect doesn't include detailed service info
    # This would require additional API calls or custom collection
    logger.info("ECS services not available in standard CloudMapper data")
    return {}
