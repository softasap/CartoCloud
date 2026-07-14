# inventory_shared/neo4j_queries.py
"""
Neo4j query helper functions for AWS resources.

Provides strongly-typed query functions for loading AWS resources from Cartography Neo4j database.
Each function returns typed dataclass models for type safety and Jinja2 compatibility.
"""

import logging
from typing import List, Optional

from .models import (
    EC2Instance, RDSDatabase, ElastiCacheCluster, ECSCluster, AWSLoadBalancer, S3Bucket, ElasticIP,
    ResourceOverviewNATGateway,
    RegionResources, ResourceOverview,
)
from .cartography_loader import Neo4jConnection

logger = logging.getLogger(__name__)


# =============================================================================
# EC2 Instances
# =============================================================================

def query_ec2_instances(
    conn: Neo4jConnection,
    account_id: str
) -> List[EC2Instance]:
    """Query EC2 instances from Neo4j.

    Args:
        conn: Active Neo4j connection
        account_id: AWS Account ID to filter instances

    Returns:
        List of EC2Instance objects
    """
    query = """
    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(v:AWSVpc)<-[:MEMBER_OF_AWS_VPC]-(s:EC2Subnet)<-[:PART_OF_SUBNET]-(i:EC2Instance)
    OPTIONAL MATCH (i)-[:TAGGED]->(t:AWSTag)
    OPTIONAL MATCH (i)-[:MEMBER_OF_EC2_SECURITY_GROUP]->(sg:EC2SecurityGroup)
    RETURN DISTINCT
        i.instanceid as instance_id,
        i.instancetype as instance_type,
        i.state as state,
        s.subnet_id as subnet_id,
        v.vpcid as vpc_id,
        i.privateipaddress as private_ip,
        i.publicipaddress as public_ip,
        collect(DISTINCT sg.groupid) as security_groups,
        collect(DISTINCT {key: t.key, value: t.value}) as tags
    ORDER BY instance_id
    """

    results = conn.run_query(query, {"account_id": account_id})

    instances = []
    for record in results:
        instance_id = record.get('instance_id')
        if not instance_id:
            continue

        # Convert tags list to dict
        tags_dict = {}
        for tag in record.get('tags', []):
            key = tag.get('key')
            value = tag.get('value')
            if key:
                tags_dict[key] = value

        instances.append(
            EC2Instance(
                instance_id=instance_id,
                instance_type=record.get('instance_type') or '',
                state=record.get('state') or '',
                vpc_id=record.get('vpc_id') or '',
                subnet_id=record.get('subnet_id') or '',
                private_ip=record.get('private_ip'),
                public_ip=record.get('public_ip'),
                security_groups=record.get('security_groups') or [],
                tags=tags_dict,
            )
        )

    return instances


# =============================================================================
# RDS Instances
# =============================================================================

def query_rds_instances(
    conn: Neo4jConnection,
    account_id: str
) -> List[RDSDatabase]:
    """Query RDS instances from Neo4j.

    Args:
        conn: Active Neo4j connection
        account_id: AWS Account ID to filter instances

    Returns:
        List of RDSDatabase objects
    """
    query = """
    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(r:RDSInstance)
    OPTIONAL MATCH (r)-[:TAGGED]->(t:AWSTag)
    WHERE r.region IS NOT NULL
    RETURN DISTINCT
        r.db_instance_identifier as db_instance_id,
        r.db_instance_identifier as db_name,
        r.engine as engine,
        r.engine_version as engine_version,
        r.db_instance_class as instance_type,
        r.db_subnet_group_name as subnet_group,
        r.db_instance_status as status,
        r.endpoint as endpoint,
        collect(DISTINCT {key: t.key, value: t.value}) as tags
    ORDER BY db_instance_id
    """

    results = conn.run_query(query, {"account_id": account_id})

    databases = []
    for record in results:
        db_instance_id = record.get('db_instance_id')
        if not db_instance_id:
            continue

        # Convert tags list to dict
        tags_dict = {}
        for tag in record.get('tags', []):
            key = tag.get('key')
            value = tag.get('value')
            if key:
                tags_dict[key] = value

        databases.append(
            RDSDatabase(
                db_instance_id=db_instance_id,
                db_name=record.get('db_name') or db_instance_id,
                engine=record.get('engine') or '',
                engine_version=record.get('engine_version') or '',
                instance_type=record.get('instance_type') or '',
                vpc_id='',  # RDS doesn't directly have VPC in this query
                subnet_group=record.get('subnet_group') or '',
                status=record.get('status') or 'available',
                endpoint=record.get('endpoint') or '',
                tags=tags_dict,
            )
        )

    return databases


# =============================================================================
# ElastiCache Clusters
# =============================================================================

def query_elasticache_clusters(
    conn: Neo4jConnection,
    account_id: str
) -> List[ElastiCacheCluster]:
    """Query ElastiCache clusters from Neo4j.

    Args:
        conn: Active Neo4j connection
        account_id: AWS Account ID to filter clusters

    Returns:
        List of ElastiCacheCluster objects
    """
    query = """
    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(v:AWSVpc)<-[:MEMBER_OF_AWS_VPC]-(s:EC2Subnet)<-[:RESOURCE]-(c:ElasticacheCluster)
    OPTIONAL MATCH (c)-[:TAGGED]->(t:AWSTag)
    RETURN DISTINCT
        c.cache_cluster_id as cluster_id,
        c.engine as engine,
        c.engine_version as engine_version,
        c.cache_node_type as node_type,
        c.num_cache_nodes as num_cache_nodes,
        v.vpcid as vpc_id,
        c.cache_subnet_group_name as subnet_group,
        c.cache_cluster_status as status,
        c.endpoint as endpoint,
        collect(DISTINCT {key: t.key, value: t.value}) as tags
    ORDER BY cluster_id
    """

    results = conn.run_query(query, {"account_id": account_id})

    clusters = []
    for record in results:
        cluster_id = record.get('cluster_id')
        if not cluster_id:
            continue

        # Convert tags list to dict
        tags_dict = {}
        for tag in record.get('tags', []):
            key = tag.get('key')
            value = tag.get('value')
            if key:
                tags_dict[key] = value

        clusters.append(
            ElastiCacheCluster(
                cluster_id=cluster_id,
                engine=record.get('engine') or '',
                engine_version=record.get('engine_version') or '',
                node_type=record.get('node_type') or '',
                num_cache_nodes=record.get('num_cache_nodes') or 1,
                vpc_id=record.get('vpc_id') or '',
                subnet_group=record.get('subnet_group') or '',
                status=record.get('status') or 'available',
                endpoint=record.get('endpoint') or '',
                tags=tags_dict,
            )
        )

    return clusters


# =============================================================================
# NAT Gateways
# =============================================================================

def query_nat_gateways(
    conn: Neo4jConnection,
    account_id: str
) -> List[ResourceOverviewNATGateway]:
    """Query NAT gateways from Neo4j.

    NAT gateways are stored as EC2Route nodes with nat_gateway_id property.

    Args:
        conn: Active Neo4j connection
        account_id: AWS Account ID to filter gateways

    Returns:
        List of ResourceOverviewNATGateway objects
    """
    query = """
    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(v:AWSVpc)<-[:MEMBER_OF_AWS_VPC]-(s:EC2Subnet)<-[:ASSOCIATED_SUBNET]-(rta:EC2RouteTableAssociation)<-[:ASSOCIATION]-(rt:EC2RouteTable)-[:ROUTE]->(r:EC2Route)
    WHERE r.nat_gateway_id IS NOT NULL
    OPTIONAL MATCH (r)-[:TAGGED]->(t:AWSTag {key: 'Name'})
    RETURN DISTINCT
        r.region as region,
        r.nat_gateway_id as resource_id,
        coalesce(t.value, r.nat_gateway_id) as resource_name,
        s.subnet_id as subnet_id,
        s.vpc_id as vpc_id,
        'NAT Gateway' as resource_type,
        'nat.' + s.subnet_id as resource_size
    ORDER BY region, resource_name
    """

    results = conn.run_query(query, {"account_id": account_id})

    return [
        ResourceOverviewNATGateway(
            resource_id=record.get('resource_id'),
            resource_name=record.get('resource_name'),
            resource_size=record.get('resource_size'),
            resource_type=record.get('resource_type'),
            subnet_id=record.get('subnet_id'),
            vpc_id=record.get('vpc_id'),
        )
        for record in results
    ]


# =============================================================================
# Elastic IPs
# =============================================================================

def query_elastic_ips(
    conn: Neo4jConnection,
    account_id: str
) -> List[ElasticIP]:
    """Query Elastic IPs from Neo4j.

    Args:
        conn: Active Neo4j connection
        account_id: AWS Account ID to filter IPs

    Returns:
        List of ElasticIP objects
    """
    query = """
    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(eip:ElasticIPAddress)
    WHERE eip.allocation_id IS NOT NULL
    OPTIONAL MATCH (eip)-[:TAGGED]->(t:AWSTag)
    OPTIONAL MATCH (i:EC2Instance)-[:ELASTIC_IP_ADDRESS]->(eip)
    RETURN DISTINCT
        eip.allocation_id as allocation_id,
        eip.public_ip as public_ip,
        eip.private_ip_address as private_ip,
        eip.domain as domain,
        i.instanceid as instance_id,
        collect(DISTINCT {key: t.key, value: t.value}) as tags
    ORDER BY allocation_id
    """

    results = conn.run_query(query, {"account_id": account_id})

    elastic_ips = []
    for record in results:
        allocation_id = record.get('allocation_id')
        if not allocation_id:
            continue

        # Convert tags list to dict
        tags_dict = {}
        for tag in record.get('tags', []):
            key = tag.get('key')
            value = tag.get('value')
            if key:
                tags_dict[key] = value

        elastic_ips.append(
            ElasticIP(
                allocation_id=allocation_id,
                public_ip=record.get('public_ip') or '',
                private_ip=record.get('private_ip'),
                instance_id=record.get('instance_id'),
                domain=record.get('domain') or '',
                tags=tags_dict,
            )
        )

    return elastic_ips


# =============================================================================
# Load Balancers
# =============================================================================

def query_load_balancers(
    conn: Neo4jConnection,
    account_id: str
) -> List[AWSLoadBalancer]:
    """Query Load Balancers from Neo4j.

    Args:
        conn: Active Neo4j connection
        account_id: AWS Account ID to filter load balancers

    Returns:
        List of AWSLoadBalancer objects
    """
    query = """
    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(v:AWSVpc)
    // ALB/NLB (LoadBalancerV2)
    OPTIONAL MATCH (lbv2:LoadBalancerV2)-[:MEMBER_OF_AWS_VPC]->(v)
    OPTIONAL MATCH (lbv2)-[:TAGGED]->(tv2:AWSTag)
    RETURN DISTINCT
        lbv2.arn as arn,
        coalesce(tv2.value, lbv2.name) as name,
        coalesce(lbv2.type, 'network') as lb_type,
        lbv2.dnsname as dns_name,
        v.vpcid as vpc_id
    ORDER BY name
    """

    results = conn.run_query(query, {"account_id": account_id})

    load_balancers = []
    for record in results:
        arn = record.get('arn')
        if not arn or arn == 'None':
            continue

        load_balancers.append(
            AWSLoadBalancer(
                arn=arn,
                name=record.get('name') or arn,
                dns_name=record.get('dns_name') or '',
                lb_type=record.get('lb_type') or 'network',
                vpc_id=record.get('vpc_id') or '',
            )
        )

    return load_balancers


# =============================================================================
# S3 Buckets
# =============================================================================

def query_s3_buckets(
    conn: Neo4jConnection,
    account_id: str
) -> List[S3Bucket]:
    """Query S3 buckets from Neo4j.

    Args:
        conn: Active Neo4j connection
        account_id: AWS Account ID to filter buckets

    Returns:
        List of S3Bucket objects
    """
    query = """
    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(b:S3Bucket)
    OPTIONAL MATCH (b)-[:TAGGED]->(t:AWSTag)
    RETURN DISTINCT
        b.name as name,
        b.region as region,
        b.creationdate as creation_date,
        collect(DISTINCT {key: t.key, value: t.value}) as tags
    ORDER BY name
    """

    results = conn.run_query(query, {"account_id": account_id})

    buckets = []
    for record in results:
        name = record.get('name')
        if not name:
            continue

        # Convert tags list to dict
        tags_dict = {}
        for tag in record.get('tags', []):
            key = tag.get('key')
            value = tag.get('value')
            if key:
                tags_dict[key] = value

        buckets.append(
            S3Bucket(
                name=name,
                region=record.get('region') or '',
                creation_date=record.get('creation_date') or '',
                tags=tags_dict,
            )
        )

    return buckets


# =============================================================================
# Resource Overview Builder
# =============================================================================

def build_resource_overview(
    conn: Neo4jConnection,
    account_id: str
) -> ResourceOverview:
    """Build complete resource overview from Neo4j.

    Queries all resource types and organizes by region.

    Args:
        conn: Active Neo4j connection
        account_id: AWS Account ID to filter resources

    Returns:
        ResourceOverview with regions organized by resource type
    """
    from collections import defaultdict

    # Group by region using defaultdict
    regions_dict: dict[str, dict[str, list]] = defaultdict(lambda: {
        'instances': [],
        'rds_instances': [],
        'elasticache_clusters': [],
        'ecs_clusters': [],
        'nat_gateways': [],
        'elastic_ips': [],
        'load_balancers': [],
        's3_buckets': [],
    })

    # Query all resources directly with region information
    # Note: Handles both cases - subnets connected via VPC or directly to account
    instance_results = conn.run_query("""
        MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(s:EC2Subnet)<-[:PART_OF_SUBNET]-(i:EC2Instance)
        OPTIONAL MATCH (s)-[:MEMBER_OF_AWS_VPC]->(v:AWSVpc)
        OPTIONAL MATCH (i)-[:TAGGED]->(t:AWSTag)
        OPTIONAL MATCH (i)-[:MEMBER_OF_EC2_SECURITY_GROUP]->(sg:EC2SecurityGroup)
        RETURN DISTINCT
            coalesce(v.region, s.region, i.region) as region,
            i.instanceid as instance_id,
            i.instancetype as instance_type,
            i.state as state,
            s.subnet_id as subnet_id,
            v.vpcid as vpc_id,
            i.privateipaddress as private_ip,
            i.publicipaddress as public_ip,
            collect(DISTINCT sg.groupid) as security_groups,
            collect(DISTINCT {key: t.key, value: t.value}) as tags
        ORDER BY region, instance_id
    """, {"account_id": account_id})

    for record in instance_results:
        region = record.get('region', 'unknown')
        instance_id = record.get('instance_id')
        if not instance_id:
            continue

        # Convert tags list to dict
        tags_dict = {}
        for tag in record.get('tags', []):
            key = tag.get('key')
            value = tag.get('value')
            if key:
                tags_dict[key] = value

        regions_dict[region]['instances'].append(
            EC2Instance(
                instance_id=instance_id,
                instance_type=record.get('instance_type') or '',
                state=record.get('state') or '',
                vpc_id=record.get('vpc_id') or '',
                subnet_id=record.get('subnet_id') or '',
                private_ip=record.get('private_ip'),
                public_ip=record.get('public_ip'),
                security_groups=record.get('security_groups') or [],
                tags=tags_dict,
            )
        )

    # Query RDS instances with region
    rds_results = conn.run_query("""
        MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(r:RDSInstance)
        OPTIONAL MATCH (r)-[:TAGGED]->(t:AWSTag)
        WHERE r.region IS NOT NULL
        RETURN DISTINCT
            r.region as region,
            r.db_instance_identifier as db_instance_id,
            r.db_instance_identifier as db_name,
            r.engine as engine,
            r.engine_version as engine_version,
            r.db_instance_class as instance_type,
            r.db_subnet_group_name as subnet_group,
            r.db_instance_status as status,
            r.endpoint as endpoint,
            collect(DISTINCT {key: t.key, value: t.value}) as tags
        ORDER BY db_instance_id
    """, {"account_id": account_id})

    for record in rds_results:
        region = record.get('region', 'unknown')
        db_instance_id = record.get('db_instance_id')
        if not db_instance_id:
            continue

        # Convert tags list to dict
        tags_dict = {}
        for tag in record.get('tags', []):
            key = tag.get('key')
            value = tag.get('value')
            if key:
                tags_dict[key] = value

        regions_dict[region]['rds_instances'].append(
            RDSDatabase(
                db_instance_id=db_instance_id,
                db_name=record.get('db_name') or db_instance_id,
                engine=record.get('engine') or '',
                engine_version=record.get('engine_version') or '',
                instance_type=record.get('instance_type') or '',
                vpc_id='',  # Not available in this query
                subnet_group=record.get('subnet_group') or '',
                status=record.get('status') or 'available',
                endpoint=record.get('endpoint') or '',
                tags=tags_dict,
            )
        )

    # Query ElastiCache clusters with region
    elasticache_results = conn.run_query("""
        MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(v:AWSVpc)<-[:MEMBER_OF_AWS_VPC]-(s:EC2Subnet)<-[:RESOURCE]-(c:ElasticacheCluster)
        OPTIONAL MATCH (c)-[:TAGGED]->(t:AWSTag)
        RETURN DISTINCT
            v.region as region,
            c.cache_cluster_id as cluster_id,
            c.engine as engine,
            c.engine_version as engine_version,
            c.cache_node_type as node_type,
            c.num_cache_nodes as num_cache_nodes,
            v.vpcid as vpc_id,
            c.cache_subnet_group_name as subnet_group,
            c.cache_cluster_status as status,
            c.endpoint as endpoint,
            collect(DISTINCT {key: t.key, value: t.value}) as tags
        ORDER BY cluster_id
    """, {"account_id": account_id})

    for record in elasticache_results:
        region = record.get('region', 'unknown')
        cluster_id = record.get('cluster_id')
        if not cluster_id:
            continue

        # Convert tags list to dict
        tags_dict = {}
        for tag in record.get('tags', []):
            key = tag.get('key')
            value = tag.get('value')
            if key:
                tags_dict[key] = value

        regions_dict[region]['elasticache_clusters'].append(
            ElastiCacheCluster(
                cluster_id=cluster_id,
                engine=record.get('engine') or '',
                engine_version=record.get('engine_version') or '',
                node_type=record.get('node_type') or '',
                num_cache_nodes=record.get('num_cache_nodes') or 1,
                vpc_id=record.get('vpc_id') or '',
                subnet_group=record.get('subnet_group') or '',
                status=record.get('status') or 'available',
                endpoint=record.get('endpoint') or '',
                tags=tags_dict,
            )
        )

    # Query ECS clusters with region
    ecs_results = conn.run_query("""
        MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(ecs:ECSCluster)
        OPTIONAL MATCH (ecs)-[:MEMBER_OF_AWS_VPC]->(v:AWSVpc)
        OPTIONAL MATCH (ecs)-[:TAGGED]->(t:AWSTag)
        RETURN DISTINCT
            coalesce(v.region, 'unknown') as region,
            ecs.name as cluster_name,
            ecs.arn as cluster_arn,
            coalesce(ecs.status, 'ACTIVE') as status,
            v.vpcid as vpc_id
        ORDER BY cluster_name
    """, {"account_id": account_id})

    for record in ecs_results:
        region = record.get('region', 'unknown')
        cluster_name = record.get('cluster_name')
        if not cluster_name:
            continue

        regions_dict[region]['ecs_clusters'].append(
            ECSCluster(
                cluster_arn=record.get('cluster_arn') or '',
                cluster_name=cluster_name,
                status=record.get('status') or 'ACTIVE',
                vpc_id=record.get('vpc_id'),
            )
        )

    # Group NAT gateways by region
    nat_results = conn.run_query("""
        MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(v:AWSVpc)<-[:MEMBER_OF_AWS_VPC]-(s:EC2Subnet)<-[:ASSOCIATED_SUBNET]-(rta:EC2RouteTableAssociation)<-[:ASSOCIATION]-(rt:EC2RouteTable)-[:ROUTE]->(r:EC2Route)
        WHERE r.nat_gateway_id IS NOT NULL
        OPTIONAL MATCH (r)-[:TAGGED]->(t:AWSTag {key: 'Name'})
        RETURN DISTINCT
            r.region as region,
            r.nat_gateway_id as resource_id,
            coalesce(t.value, r.nat_gateway_id) as resource_name,
            s.subnet_id as subnet_id,
            s.vpc_id as vpc_id,
            'NAT Gateway' as resource_type,
            'nat.' + s.subnet_id as resource_size
        ORDER BY region, resource_name
    """, {"account_id": account_id})

    for record in nat_results:
        region = record.get('region', 'unknown')
        regions_dict[region]['nat_gateways'].append(
            ResourceOverviewNATGateway(
                resource_id=record.get('resource_id') or '',
                resource_name=record.get('resource_name') or '',
                resource_size=record.get('resource_size') or '',
                resource_type='NAT Gateway',
                subnet_id=record.get('subnet_id') or '',
                vpc_id=record.get('vpc_id') or '',
            )
        )

    # Group Elastic IPs by region
    eip_results = conn.run_query("""
        MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(eip:ElasticIPAddress)
        WHERE eip.allocation_id IS NOT NULL
        OPTIONAL MATCH (eip)-[:TAGGED]->(t:AWSTag)
        OPTIONAL MATCH (i:EC2Instance)-[:ELASTIC_IP_ADDRESS]->(eip)
        RETURN DISTINCT
            coalesce(eip.region, 'global') as region,
            eip.allocation_id as allocation_id,
            eip.public_ip as public_ip,
            eip.private_ip_address as private_ip,
            eip.domain as domain,
            i.instanceid as instance_id,
            collect(DISTINCT {key: t.key, value: t.value}) as tags
        ORDER BY allocation_id
    """, {"account_id": account_id})

    for record in eip_results:
        region = record.get('region', 'global')
        allocation_id = record.get('allocation_id')
        if not allocation_id:
            continue

        # Convert tags list to dict
        tags_dict = {}
        for tag in record.get('tags', []):
            key = tag.get('key')
            value = tag.get('value')
            if key:
                tags_dict[key] = value

        regions_dict[region]['elastic_ips'].append(
            ElasticIP(
                allocation_id=allocation_id,
                public_ip=record.get('public_ip') or '',
                private_ip=record.get('private_ip'),
                instance_id=record.get('instance_id'),
                domain=record.get('domain') or '',
                tags=tags_dict,
            )
        )

    # Query Load Balancers with region
    lb_results = conn.run_query("""
        MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(v:AWSVpc)
        OPTIONAL MATCH (lbv2:LoadBalancerV2)-[:MEMBER_OF_AWS_VPC]->(v)
        OPTIONAL MATCH (lbv2)-[:TAGGED]->(tv2:AWSTag)
        RETURN DISTINCT
            v.region as region,
            lbv2.arn as arn,
            coalesce(tv2.value, lbv2.name) as name,
            coalesce(lbv2.type, 'network') as lb_type,
            lbv2.dnsname as dns_name,
            v.vpcid as vpc_id
        ORDER BY region, name
    """, {"account_id": account_id})

    for record in lb_results:
        region = record.get('region', 'unknown')
        arn = record.get('arn')
        if not arn or arn == 'None':
            continue

        regions_dict[region]['load_balancers'].append(
            AWSLoadBalancer(
                arn=arn,
                name=record.get('name') or arn,
                dns_name=record.get('dns_name') or '',
                lb_type=record.get('lb_type') or 'network',
                vpc_id=record.get('vpc_id') or '',
            )
        )

    # Group S3 buckets by region
    s3_results = conn.run_query("""
        MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(b:S3Bucket)
        OPTIONAL MATCH (b)-[:TAGGED]->(t:AWSTag)
        RETURN DISTINCT
            b.name as name,
            b.region as region,
            b.creationdate as creation_date,
            collect(DISTINCT {key: t.key, value: t.value}) as tags
        ORDER BY name
    """, {"account_id": account_id})

    for record in s3_results:
        bucket_region = record.get('region') or 'global'
        name = record.get('name')
        if not name:
            continue

        # Convert tags list to dict
        tags_dict = {}
        for tag in record.get('tags', []):
            key = tag.get('key')
            value = tag.get('value')
            if key:
                tags_dict[key] = value

        regions_dict[bucket_region]['s3_buckets'].append(
            S3Bucket(
                name=name,
                region=bucket_region,
                creation_date=record.get('creation_date') or '',
                tags=tags_dict,
            )
        )

    # Build RegionResources objects
    region_resources_list = []
    for region, resources in sorted(regions_dict.items()):
        region_resources = RegionResources(
            region=region,
            instances=resources['instances'],
            rds_instances=resources['rds_instances'],
            elasticache_clusters=resources['elasticache_clusters'],
            ecs_clusters=resources['ecs_clusters'],
            nat_gateways=resources['nat_gateways'],
            elastic_ips=resources['elastic_ips'],
            load_balancers=resources['load_balancers'],
            s3_buckets=resources['s3_buckets'],
        )
        region_resources_list.append(region_resources)

    return ResourceOverview(
        regions=region_resources_list,
        neo4j_connected=True,
    )


# =============================================================================
# High-level 4+1 view queries (highlevel_4p1 renderer)
#
# Selection is by AWS tags via the Cartography :TAGGED -> :AWSTag mechanism.
# Tags are SEPARATE nodes (never inline properties). These queries are
# schema-robust (constitution principle V): they union label variants
# (Database|RDSInstance, AWSLoadBalancerV2|LoadBalancerV2) and edge variants,
# and recover EC2/ASG membership because EC2 instances carry no Environment tag.
# Parameterized by $env (Environment tag value) and $project (Project tag value).
# =============================================================================

# Q-VPC: tagged VPC (both Environment AND Project) + its attached Internet Gateways.
# Returns: vpc_id, cidr, region, igw_ids (list). Empty for envs with no tagged VPC.
HIGHLEVEL_VPC_IGW_QUERY = """
MATCH (v:AWSVpc)-[:TAGGED]->(:AWSTag {key:'Environment', value:$env})
MATCH (v)-[:TAGGED]->(:AWSTag {key:'Project',     value:$project})
OPTIONAL MATCH (ig:AWSInternetGateway)-[:ATTACHED_TO]->(v)
WITH v, collect(DISTINCT ig.id) AS igw_ids
RETURN v.vpcid AS vpc_id,
       v.primary_cidr_block AS cidr,
       v.region AS region,
       igw_ids
"""

# Q-DB: RDS for the env (union Database|RDSInstance label). endpoint field varies.
HIGHLEVEL_DATABASE_QUERY = """
MATCH (d) WHERE (d:Database OR d:RDSInstance)
MATCH (d)-[:TAGGED]->(:AWSTag {key:'Environment', value:$env})
MATCH (d)-[:TAGGED]->(:AWSTag {key:'Project',     value:$project})
RETURN d.db_instance_identifier AS identifier,
       d.engine AS engine,
       coalesce(d.endpoint_address, d.endpoint) AS endpoint
"""

# Q-LB: Load balancers (union label) + their EC2 targets via the indirect hop
# (there is no TargetGroup node): EXPOSE -> EC2PrivateIp <- ENI <- EC2Instance.
HIGHLEVEL_LOADBALANCER_QUERY = """
MATCH (lb) WHERE (lb:AWSLoadBalancerV2 OR lb:LoadBalancerV2)
MATCH (lb)-[:TAGGED]->(:AWSTag {key:'Environment', value:$env})
MATCH (lb)-[:TAGGED]->(:AWSTag {key:'Project',     value:$project})
OPTIONAL MATCH (lb)-[:EXPOSE]->(:EC2PrivateIp)
         <-[:PRIVATE_IP_ADDRESS]-(:NetworkInterface)
         <-[:NETWORK_INTERFACE]-(i:EC2Instance)
WITH lb, collect(DISTINCT i.instanceid) AS target_ids
RETURN lb.name AS name,
       coalesce(lb.dnsname, lb.dns_name) AS dns_name,
       coalesce(lb.type, 'network') AS lb_type,
       target_ids
"""

# Q-ASG: ASGs in the env (ASG is UNTAGGED -> matched by name prefix) with their
# non-terminated member EC2 instances. Project is on the instance, filtered in Python.
HIGHLEVEL_ASG_QUERY = """
MATCH (i:EC2Instance)-[:MEMBER_AUTO_SCALE_GROUP]->(a:AutoScalingGroup)
WHERE a.name STARTS WITH $env AND i.state <> 'terminated'
OPTIONAL MATCH (i)-[:TAGGED]->(nt:AWSTag {key:'Name'})
OPTIONAL MATCH (i)-[:TAGGED]->(pt:AWSTag {key:'Project'})
WITH a, i, nt, pt
RETURN a.name AS asg,
       i.instanceid AS instance_id,
       i.instancetype AS instance_type,
       i.state AS state,
       i.availabilityzone AS az,
       nt.value AS name,
       pt.value AS project
"""

# Q-STANDALONE: EC2 instances in the env that are NOT in any ASG (Project-tagged,
# non-terminated, env membership inferred from an Environment tag or a tag value
# starting with the env, e.g. a Name like 'premapp-prod-eu-bastion').
HIGHLEVEL_STANDALONE_QUERY = """
MATCH (i:EC2Instance)-[:TAGGED]->(:AWSTag {key:'Project', value:$project})
WHERE NOT (i)-[:MEMBER_AUTO_SCALE_GROUP]->(:AutoScalingGroup)
  AND i.state <> 'terminated'
  AND EXISTS {
    MATCH (i)-[:TAGGED]->(t:AWSTag)
    WHERE (t.key='Environment' AND t.value=$env) OR t.value STARTS WITH $env
  }
OPTIONAL MATCH (i)-[:TAGGED]->(nt:AWSTag {key:'Name'})
RETURN i.instanceid AS instance_id,
       i.instancetype AS instance_type,
       i.state AS state,
       i.availabilityzone AS az,
       nt.value AS name
"""
