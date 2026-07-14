# inventory_shared/cartography_loader.py
"""
Cartography Neo4j data loader.

Loads AWS resource data from Cartography's Neo4j database.
"""

import logging
from typing import Any, Dict, List, Optional

from .models import (
    EKSCluster, EC2Instance, ECSCluster, AWSLoadBalancer,
    RDSDatabase, ElastiCacheCluster, ECSService, ECSContainer, ECSClusterEnhanced,
    EnvironmentOverview, AutoScalingGroup, VPC, InternetGateway,
)

logger = logging.getLogger(__name__)

# Global flag to skip Neo4j connection entirely (set by --no-neo4j CLI flag)
NEO4J_ENABLED = True

# Try to import neo4j, but make it optional
try:
    from neo4j import GraphDatabase
    NEO4J_AVAILABLE = True
except ImportError:
    NEO4J_AVAILABLE = False
    logger.warning("neo4j package not available. Cartography integration will be disabled.")


class Neo4jConnection:
    """Neo4j connection wrapper with graceful failure handling."""

    def __init__(
        self,
        uri: str = "bolt://localhost:7687",
        database: str = "neo4j",
        username: str = "",
        password: str = ""
    ):
        self.uri = uri
        self.database = database
        self.username = username
        self.password = password
        self.driver = None
        self.connected = False

    def connect(self) -> bool:
        """Attempt to connect to Neo4j. Returns True if successful."""
        if not NEO4J_AVAILABLE:
            logger.warning("Cannot connect: neo4j package not installed")
            return False

        try:
            auth = None
            if self.username:
                auth = (self.username, self.password)

            self.driver = GraphDatabase.driver(
                self.uri,
                auth=auth
            )

            self.driver.verify_connectivity()

            if self.database and self.database != "neo4j":
                try:
                    with self.driver.session(database=self.database) as session:
                        session.run("RETURN 1 LIMIT 1")
                except Exception as e:
                    logger.warning(f"Database '{self.database}' not accessible: {e}")
                    self.database = "neo4j"

            self.connected = True
            logger.info(f"Connected to Neo4j at {self.uri}, database: {self.database}")
            return True
        except Exception as e:
            logger.warning(f"Failed to connect to Neo4j at {self.uri}: {e}")
            self.driver = None
            self.connected = False
            return False

    def close(self):
        """Close the Neo4j connection."""
        if self.driver:
            self.driver.close()
            self.driver = None
            self.connected = False

    def run_query(self, query: str, params: Dict[str, Any] | None = None, database: str | None = None) -> List[Dict[str, Any]]:
        """Run a Cypher query and return results as list of dicts.

        Args:
            query: Cypher query string
            params: Query parameters
            database: Database to use (defaults to self.database)
        """
        if not self.connected or not self.driver:
            return []

        try:
            db = database or self.database
            with self.driver.session(database=db) as session:
                result = session.run(query, params or {})
                return [record.data() for record in result]
        except Exception as e:
            logger.error(f"Neo4j query error: {e}")
            return []


def connect_to_neo4j(
    uri: str = "bolt://localhost:7687",
    database: str = "neo4j",
    username: str = "",
    password: str = ""
) -> Optional[Neo4jConnection]:
    """Create and return a Neo4j connection.

    Returns None if:
    - NEO4J_ENABLED is False (--no-neo4j flag was used)
    - neo4j package is unavailable
    - Connection fails

    Args:
        uri: Neo4j connection URI
        database: Database name (default: "neo4j")
        username: Optional username for authentication
        password: Optional password for authentication

    Returns:
        Neo4jConnection object if successful, None otherwise
    """
    if not NEO4J_ENABLED:
        logger.info("Neo4j integration disabled by --no-neo4j flag")
        return None

    if not NEO4J_AVAILABLE:
        logger.warning("Cannot connect: neo4j package not installed")
        return None

    conn = Neo4jConnection(uri, database, username, password)
    if conn.connect():
        return conn
    return None


def disable_neo4j() -> None:
    """Disable Neo4j integration (called when --no-neo4j flag is used)."""
    global NEO4J_ENABLED
    NEO4J_ENABLED = False
    logger.info("Neo4j integration disabled")


def load_cartography_eks_clusters(conn: Neo4jConnection, account_id: str) -> Dict[str, EKSCluster]:
    """Load EKS clusters from Cartography Neo4j.

    Args:
        conn: Active Neo4j connection
        account_id: AWS account ID to filter clusters

    Returns:
        Dict mapping cluster name to EKSCluster object
    """
    if not conn or not conn.connected:
        return {}

    query = """
    MATCH (c:EKSCluster)
    WHERE c.arn CONTAINS $account_id
    RETURN c.name as name, c.arn as arn, c.endpoint as endpoint,
           c.version as version
    """

    results = conn.run_query(query, {"account_id": account_id})
    clusters = {}

    for record in results:
        name = record.get('name')
        if name:
            # Query for VPCs, subnets, and security groups associated with this cluster
            rel_query = """
            MATCH (c:EKSCluster {name: $name})
            OPTIONAL MATCH (c)-[r:MEMBER_OF_AWS_VPC]->(v:AWSVpc)
            OPTIONAL MATCH (c)-[r2:ASSOCIATED_SUBNET]->(s:EC2Subnet)
            OPTIONAL MATCH (c)-[r3:PROTECTS]->(sg:EC2SecurityGroup)
            RETURN collect(DISTINCT v.vpc_id) as vpc_ids,
                   collect(DISTINCT s.subnet_id) as subnet_ids,
                   collect(DISTINCT sg.group_id) as sg_ids
            """
            rel_results = conn.run_query(rel_query, {"name": name})
            rel_data = rel_results[0] if rel_results else {}

            cluster = EKSCluster(
                name=name,
                arn=record.get('arn', ''),
                endpoint=record.get('endpoint', ''),
                version=record.get('version', ''),
                vpc_ids=rel_data.get('vpc_id', []) or [],
                subnet_ids=rel_data.get('subnet_id', []) or [],
                security_group_ids=rel_data.get('sg_id', []) or []
            )
            clusters[name] = cluster

    logger.info(f"Loaded {len(clusters)} EKS clusters from Neo4j")
    return clusters


def load_cartography_ecs_clusters(
    conn: Neo4jConnection,
    account_id: str,
    region: str | None = None
) -> Dict[str, ECSCluster]:
    """Load ECS clusters from Cartography Neo4j.

    Args:
        conn: Active Neo4j connection
        account_id: AWS account ID to filter clusters
        region: Optional AWS region to filter clusters

    Returns:
        Dict mapping cluster name to ECSCluster object
    """
    if not conn or not conn.connected:
        return {}

    # Base query - filter by region if specified
    if region:
        query = """
        MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(ecs:ECSCluster)-[:MEMBER_OF_AWS_VPC]->(v:AWSVpc {region: $region})
        RETURN ecs.name as name, ecs.arn as arn, ecs.status as status
        """
        params = {"account_id": account_id, "region": region}
    else:
        query = """
        MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(ecs:ECSCluster)
        RETURN ecs.name as name, ecs.arn as arn, ecs.status as status
        """
        params = {"account_id": account_id}

    results = conn.run_query(query, params)
    clusters = {}

    for record in results:
        name = record.get('name')
        if name:
            # Query for VPC associated with this cluster
            vpc_query = """
            MATCH (ecs:ECSCluster {name: $name})
            OPTIONAL MATCH (ecs)-[:MEMBER_OF_AWS_VPC]->(v:AWSVpc)
            RETURN v.vpcid as vpc_id
            """
            vpc_results = conn.run_query(vpc_query, {"name": name})
            vpc_id = None
            if vpc_results and vpc_results[0].get('vpc_id'):
                vpc_id = vpc_results[0].get('vpc_id')

            cluster = ECSCluster(
                cluster_arn=record.get('arn', ''),
                cluster_name=name,
                status=record.get('status', 'ACTIVE'),
                vpc_id=vpc_id
            )
            clusters[name] = cluster

    logger.info(f"Loaded {len(clusters)} ECS clusters from Neo4j")
    return clusters


def load_cartography_instances_with_roles(
    conn: Neo4jConnection,
    account_id: str,
    instances: Dict[str, EC2Instance]
) -> Dict[str, str]:
    """Load IAM role associations for EC2 instances from Cartography.

    Args:
        conn: Active Neo4j connection
        account_id: AWS account ID to filter
        instances: Dict of existing EC2Instance objects to enrich

    Returns:
        Dict mapping instance_id to IAM role name
    """
    if not conn or not conn.connected:
        return {}

    # Query for IAM instance profile relationships
    query = """
    MATCH (i:EC2Instance)-[:INSTANCE_PROFILE]->(ip:AWSInstanceProfile)-[:HAS_ROLE]->(r:AWSRole)
    RETURN i.instance_id as instance_id, r.role_name as role_name
    """

    results = conn.run_query(query)
    iam_roles = {}

    for record in results:
        instance_id = record.get('instance_id')
        role_name = record.get('role_name')
        if instance_id and role_name:
            iam_roles[instance_id] = role_name
            # Enrich the instance object if it exists
            if instance_id in instances:
                instances[instance_id].iam_role = role_name

    logger.info(f"Loaded IAM roles for {len(iam_roles)} instances from Neo4j")
    return iam_roles


def load_cartography_instance_iam_roles(
    conn: Neo4jConnection,
    instance_ids: List[str]
) -> Dict[str, str]:
    """Get IAM roles for specific instances.

    Args:
        conn: Active Neo4j connection
        instance_ids: List of instance IDs to query

    Returns:
        Dict mapping instance_id to IAM role name
    """
    if not conn or not conn.connected or not instance_ids:
        return {}

    query = """
    MATCH (i:EC2Instance)-[:INSTANCE_PROFILE]->(ip:AWSInstanceProfile)-[:HAS_ROLE]->(r:AWSRole)
    WHERE i.instance_id IN $instance_ids
    RETURN i.instance_id as instance_id, r.role_name as role_name
    """

    results = conn.run_query(query, {"instance_ids": instance_ids})
    return {r.get('instance_id'): r.get('role_name') for r in results if r.get('instance_id')}


def load_entity_relationships(
    conn: Neo4jConnection,
    entity_id: str,
    entity_type: str = "EC2Instance"
) -> Dict:
    """Load all relationships for a specific entity.

    Args:
        conn: Active Neo4j connection
        entity_id: ID of the entity (instance_id, cluster_name, etc.)
        entity_type: Type of entity for label matching

    Returns:
        Dict of relationship types to connected entities
    """
    if not conn or not conn.connected:
        return {}

    # Generic query to find all relationships
    query = f"""
    MATCH (n:{entity_type} {{{'_id': $entity_id}}})-[r]-(m)
    RETURN type(r) as rel_type, labels(m) as node_labels, m as node
    LIMIT 100
    """

    results = conn.run_query(query, {"entity_id": entity_id})

    relationships = {}
    for record in results:
        rel_type = record.get('rel_type')
        if rel_type:
            if rel_type not in relationships:
                relationships[rel_type] = []
            relationships[rel_type].append(record.get('node'))

    return relationships


def load_cartography_load_balancers(
    conn: Neo4jConnection,
    instance_id: str
) -> List[AWSLoadBalancer]:
    """Query load balancers for a specific instance.

    Args:
        conn: Active Neo4j connection
        instance_id: EC2 instance ID

    Returns:
        List of AWSLoadBalancer objects that have this instance registered
    """
    if not conn or not conn.connected:
        return []

    # Query for both ELB (MEMBER_OF_ELB) and ALB/NLB (MEMBER_OF_TARGET_GROUP)
    query = """
    MATCH (i:EC2Instance {instance_id: $instance_id})
    OPTIONAL MATCH (i)-[:MEMBER_OF_ELB]->(lb:LoadBalancer)
    OPTIONAL MATCH (i)-[:MEMBER_OF_TARGET_GROUP]->(tg:TargetGroup)-[:MEMBER_OF_LB]->(lb:LoadBalancer)
    RETURN DISTINCT lb.load_balancer_arn as arn,
                    lb.load_balancer_name as name,
                    lb.dns_name as dns_name,
                    lb.vpc_id as vpc_id
    """

    results = conn.run_query(query, {"instance_id": instance_id})

    load_balancers = []
    for record in results:
        arn = record.get('arn')
        if arn:
            # Determine LB type from ARN
            if 'app/' in arn or 'application/' in arn.lower():
                lb_type = "application"
            elif 'net/' in arn or 'network/' in arn.lower():
                lb_type = "network"
            elif 'amazonaws.com' in arn:
                lb_type = "network"  # Classic ELB
            else:
                lb_type = "gateway"

            lb = AWSLoadBalancer(
                arn=arn,
                name=record.get('name', arn_to_name(arn)),
                dns_name=record.get('dns_name', ''),
                lb_type=lb_type,
                vpc_id=record.get('vpc_id', ''),
                registered_instances=[instance_id]
            )
            load_balancers.append(lb)

    return load_balancers


def load_cartography_all_instance_load_balancers(
    conn: Neo4jConnection,
    instance_ids: List[str]
) -> Dict[str, List[AWSLoadBalancer]]:
    """Query load balancers for multiple instances.

    Args:
        conn: Active Neo4j connection
        instance_ids: List of EC2 instance IDs

    Returns:
        Dict mapping instance_id to list of AWSLoadBalancer objects
    """
    if not conn or not conn.connected or not instance_ids:
        return {}

    result: Dict[str, List[AWSLoadBalancer]] = {}
    for instance_id in instance_ids:
        lbs = load_cartography_load_balancers(conn, instance_id)
        if lbs:
            result[instance_id] = lbs

    return result


def arn_to_name(arn: str) -> str:
    """Extract resource name from ARN."""
    if not arn:
        return "unknown"
    if '/' in arn:
        return arn.split('/')[-1].split(':')[0]
    return arn


def load_cartography_instance_details(
    conn: Neo4jConnection,
    instance_id: str
) -> Dict[str, Any]:
    """Load detailed instance information from Cartography Neo4j.

    Fetches comprehensive instance data including:
    - VPC and subnet information
    - Security groups
    - Instance profile and IAM role
    - Tags
    - Key pair

    Args:
        conn: Active Neo4j connection
        instance_id: EC2 instance ID

    Returns:
        Dict with instance details (vpc, subnet, security_groups, instance_profile, tags, etc.)
    """
    if not conn or not conn.connected:
        return {}

    # Query for instance with related resources
    query = """
    MATCH (i:EC2Instance {instanceid: $instance_id})
    OPTIONAL MATCH (i)-[:PART_OF_SUBNET]->(s:EC2Subnet)
    OPTIONAL MATCH (s)-[:MEMBER_OF_AWS_VPC]->(v:AWSVpc)
    OPTIONAL MATCH (i)-[:MEMBER_OF_EC2_SECURITY_GROUP]->(sg:EC2SecurityGroup)
    OPTIONAL MATCH (i)-[:INSTANCE_PROFILE]->(ip:AWSInstanceProfile)
    OPTIONAL MATCH (ip)-[:ASSOCIATED_WITH]->(r:AWSRole)
    OPTIONAL MATCH (i)-[:TAGGED]->(t:AWSTag)
    OPTIONAL MATCH (i)-[:SSH_LOGIN_TO]->(k:EC2KeyPair)
    OPTIONAL MATCH (s)-[:TAGGED]->(st:AWSTag)
    RETURN i.instanceid as instance_id,
           i.instancetype as instance_type,
           i.state as state,
           i.architecture as architecture,
           i.privateipaddress as private_ip,
           i.publicdnsname as public_dns,
           i.availabilityzone as availability_zone,
           i.imageid as image_id,
           i.launchtime as launch_time,
           s.subnet_id as subnet_id,
           s.cidr_block as subnet_cidr,
           s.availability_zone as subnet_az,
           s.map_public_ip_on_launch as map_public_ip_on_launch,
           s.name as subnet_name,
           collect(DISTINCT {key: st.key, value: st.value}) as subnet_tags,
           v.vpcid as vpc_id,
           v.primary_cidr_block as vpc_cidr,
           v.is_default as vpc_is_default,
           collect(DISTINCT sg.groupid) as sg_ids,
           collect(DISTINCT sg.name) as sg_names,
           collect(DISTINCT sg.description) as sg_descriptions,
           ip.instance_profile_name as instance_profile_name,
           ip.arn as instance_profile_arn,
           r.name as iam_role_name,
           collect(DISTINCT {key: t.key, value: t.value}) as tags,
           k.keyname as key_pair_name
    """

    result = conn.run_query(query, {"instance_id": instance_id})
    if not result:
        return {}

    record = result[0]

    # Build security groups list
    security_groups = []
    sg_ids = record.get('sg_ids', [])
    sg_names = record.get('sg_names', [])
    sg_descriptions = record.get('sg_descriptions', [])

    for i, sg_id in enumerate(sg_ids):
        security_groups.append({
            'group_id': sg_id,
            'name': sg_names[i] if i < len(sg_names) else sg_id,
            'description': sg_descriptions[i] if i < len(sg_descriptions) else ''
        })

    # Extract subnet name from tags (look for "Name" tag)
    subnet_name = record.get('subnet_name')  # Use name field from Neo4j if available
    if not subnet_name:
        subnet_tags = record.get('subnet_tags', [])
        for tag in subnet_tags:
            if tag.get('key') == 'Name':
                subnet_name = tag.get('value')
                break

    return {
        'instance_id': record.get('instance_id'),
        'instance_type': record.get('instance_type'),
        'state': record.get('state'),
        'architecture': record.get('architecture'),
        'private_ip': record.get('private_ip'),
        'public_dns': record.get('public_dns'),
        'availability_zone': record.get('availability_zone'),
        'image_id': record.get('image_id'),
        'launch_time': record.get('launch_time'),
        'subnet_id': record.get('subnet_id'),
        'subnet_cidr': record.get('subnet_cidr'),
        'subnet_az': record.get('subnet_az'),
        'subnet_name': subnet_name,
        'map_public_ip_on_launch': record.get('map_public_ip_on_launch', False),
        'vpc_id': record.get('vpc_id'),
        'vpc_cidr': record.get('vpc_cidr'),
        'vpc_is_default': record.get('vpc_is_default', False),
        'security_groups': security_groups,
        'instance_profile_name': record.get('instance_profile_name'),
        'instance_profile_arn': record.get('instance_profile_arn'),
        'iam_role_name': record.get('iam_role_name'),
        'tags': record.get('tags', []),
        'key_pair_name': record.get('key_pair_name'),
    }


def load_cartography_vpc_overview_data(
    conn: Neo4jConnection,
    account_id: str
) -> Dict[str, Dict[str, Any]]:
    """Load VPC overview data from Cartography Neo4j.

    Fetches all resources for VPCs in a specific account that have at least
    one EC2 instance. Organizes resources by VPC and subnet for diagram generation.

    Args:
        conn: Active Neo4j connection
        account_id: AWS Account ID to filter VPCs (e.g., "914269750698")

    Returns:
        Dict mapping vpc_id to VPC overview data with:
        - vpc_id, vpc_name, vpc_cidr, region, is_default
        - subnets: dict of subnet_id -> {instances, load_balancers, elasticache}
        - db_subnet_groups: list of {name, description, subnet_ids, rds_instances}
        - internet_gateways: list of {igw_id}
        - nat_gateways: list of {nat_gateway_id, subnet_id}
        - eks_clusters: list of {name, arn}
        - ecs_clusters: list of {name, arn}
    """
    if not conn or not conn.connected:
        return {}

    result: Dict[str, Dict[str, Any]] = {}

    # First, find all VPCs that have at least one EC2 instance, filtered by account
    # Handles both: subnets with MEMBER_OF_AWS_VPC OR direct RESOURCE to account
    vpc_query = """
    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(v:AWSVpc)
    WHERE EXISTS {
        MATCH (i:EC2Instance)-[:PART_OF_SUBNET]->(s:EC2Subnet)
        WHERE (s)-[:MEMBER_OF_AWS_VPC]->(v) OR (s.vpc_id = v.id)
    }
    RETURN DISTINCT
        v.vpcid as vpc_id,
        v.primary_cidr_block as vpc_cidr,
        v.region as region,
        v.is_default as is_default
    """

    vpc_results = conn.run_query(vpc_query, {"account_id": account_id})

    for vpc_record in vpc_results:
        vpc_id = vpc_record.get('vpc_id')
        if not vpc_id:
            continue

        # Initialize VPC overview
        result[vpc_id] = {
            'vpc_id': vpc_id,
            'vpc_name': vpc_id,  # Will be updated from tags if available
            'vpc_cidr': vpc_record.get('vpc_cidr') or '',
            'region': vpc_record.get('region') or '',
            'is_default': vpc_record.get('is_default', False),
            'subnets': {},
            'db_subnet_groups': [],
            'internet_gateways': [],
            'nat_gateways': [],
            'eks_clusters': [],
            'ecs_clusters': [],
        }

    # Load subnet details with instances (RDS handled separately via DB subnet groups)
    # Handles both: subnets with MEMBER_OF_AWS_VPC OR matching vpc_id property
    subnet_query = """
    MATCH (s:EC2Subnet)
    WHERE EXISTS {
        MATCH (v:AWSVpc)
        WHERE v.vpcid IN $vpc_ids AND ((s)-[:MEMBER_OF_AWS_VPC]->(v) OR s.vpc_id = v.id)
    }
    OPTIONAL MATCH (i:EC2Instance)-[:PART_OF_SUBNET]->(s)
    OPTIONAL MATCH (i)-[:TAGGED]->(t:AWSTag {key: 'Name'})
    OPTIONAL MATCH (v_match:AWSVpc)
    WHERE v_match.vpcid IN $vpc_ids AND ((s)-[:MEMBER_OF_AWS_VPC]->(v_match) OR s.vpc_id = v_match.id)
    RETURN
        v_match.vpcid as vpc_id,
        s.subnet_id as subnet_id,
        s.cidr_block as cidr,
        s.availability_zone as az,
        s.map_public_ip_on_launch as map_public_ip,
        s.name as subnet_name,
        collect(DISTINCT {id: i.instanceid, type: i.instancetype, state: i.state, name: t.value}) as instances
    """

    vpc_ids = list(result.keys())
    subnet_results = conn.run_query(subnet_query, {"vpc_ids": vpc_ids})

    for record in subnet_results:
        vpc_id = record.get('vpc_id')
        subnet_id = record.get('subnet_id')
        if not vpc_id or not subnet_id:
            continue

        # Get subnet name from tags
        subnet_name = record.get('subnet_name')

        result[vpc_id]['subnets'][subnet_id] = {
            'subnet_id': subnet_id,
            'cidr': record.get('cidr') or '',
            'az': record.get('az') or '',
            'map_public_ip_on_launch': record.get('map_public_ip', False),
            'subnet_name': subnet_name,
            'instances': [i for i in record.get('instances', []) if i.get('id')],
            'load_balancers': [],
        }

    # Load DB Subnet Groups with their subnets and RDS instances
    # Handles both: subnets with MEMBER_OF_AWS_VPC OR matching vpc_id property
    dsg_query = """
    MATCH (dsg:DBSubnetGroup)-[:RESOURCE]->(s:EC2Subnet)
    WHERE EXISTS {
        MATCH (v:AWSVpc)
        WHERE v.vpcid IN $vpc_ids AND ((s)-[:MEMBER_OF_AWS_VPC]->(v) OR s.vpc_id = v.id)
    }
    OPTIONAL MATCH (r:RDSInstance)-[:MEMBER_OF_DB_SUBNET_GROUP]->(dsg)
    OPTIONAL MATCH (v_match:AWSVpc)
    WHERE v_match.vpcid IN $vpc_ids AND ((s)-[:MEMBER_OF_AWS_VPC]->(v_match) OR s.vpc_id = v_match.id)
    RETURN
        v_match.vpcid as vpc_id,
        dsg.name as dsg_name,
        dsg.description as dsg_description,
        collect(DISTINCT s.subnet_id) as subnet_ids,
        collect(DISTINCT {
            db_instance_identifier: r.db_instance_identifier,
            engine: r.engine,
            instance_class: r.db_instance_class,
            az: r.availability_zone
        }) as rds_instances
    """

    dsg_results = conn.run_query(dsg_query, {"vpc_ids": vpc_ids})

    for record in dsg_results:
        vpc_id = record.get('vpc_id')
        if not vpc_id or vpc_id not in result:
            continue

        # Filter out None RDS instances (db_instance_identifier is the key now)
        rds_instances = [r for r in record.get('rds_instances', []) if r.get('db_instance_identifier')]

        # Only add DB subnet groups that have RDS instances
        if rds_instances:
            result[vpc_id]['db_subnet_groups'].append({
                'name': record.get('dsg_name'),
                'description': record.get('dsg_description', ''),
                'subnet_ids': record.get('subnet_ids', []),
                'rds_instances': rds_instances,
            })

    # Load Load Balancers (connected via SUBNET relationship)
    # Load Load Balancers (connected via SUBNET relationship)
    # Handles both: subnets with MEMBER_OF_AWS_VPC OR matching vpc_id property
    lb_query = """
    MATCH (lb:LoadBalancerV2)-[:SUBNET]->(s:EC2Subnet)
    WHERE EXISTS {
        MATCH (v:AWSVpc)
        WHERE v.vpcid IN $vpc_ids AND ((s)-[:MEMBER_OF_AWS_VPC]->(v) OR s.vpc_id = v.id)
    }
    OPTIONAL MATCH (v_match:AWSVpc)
    WHERE v_match.vpcid IN $vpc_ids AND ((s)-[:MEMBER_OF_AWS_VPC]->(v_match) OR s.vpc_id = v_match.id)
    RETURN
        v_match.vpcid as vpc_id,
        s.subnet_id as subnet_id,
        lb.name as name,
        coalesce(lb.dnsname, lb.dns_name) as dns_name,
        lb.type as lb_type,
        lb.scheme as scheme,
        lb.arn as arn
    UNION
    MATCH (lb:LoadBalancer)-[:SUBNET]->(s:EC2Subnet)
    WHERE EXISTS {
        MATCH (v:AWSVpc)
        WHERE v.vpcid IN $vpc_ids AND ((s)-[:MEMBER_OF_AWS_VPC]->(v) OR s.vpc_id = v.id)
    }
    OPTIONAL MATCH (v_match:AWSVpc)
    WHERE v_match.vpcid IN $vpc_ids AND ((s)-[:MEMBER_OF_AWS_VPC]->(v_match) OR s.vpc_id = v_match.id)
    RETURN
        v_match.vpcid as vpc_id,
        s.subnet_id as subnet_id,
        coalesce(lb.name, lb.load_balancer_name) as name,
        coalesce(lb.dns_name, lb.dnsname) as dns_name,
        'classic' as lb_type,
        'internet-facing' as scheme,
        lb.arn as arn
    """

    lb_results = conn.run_query(lb_query, {"vpc_ids": vpc_ids})

    for record in lb_results:
        vpc_id = record.get('vpc_id')
        subnet_id = record.get('subnet_id')
        if vpc_id in result and subnet_id in result[vpc_id]['subnets']:
            result[vpc_id]['subnets'][subnet_id]['load_balancers'].append({
                'name': record.get('name'),
                'dns_name': record.get('dns_name'),
                'type': record.get('lb_type'),
                'scheme': record.get('scheme'),
                'arn': record.get('arn'),
            })

    # Load Internet Gateways
    igw_query = """
    MATCH (ig:AWSInternetGateway)-[:ATTACHED_TO]->(v:AWSVpc)
    WHERE v.vpcid IN $vpc_ids
    RETURN v.vpcid as vpc_id, ig.id as igw_id
    """

    igw_results = conn.run_query(igw_query, {"vpc_ids": vpc_ids})

    for record in igw_results:
        vpc_id = record.get('vpc_id')
        igw_id = record.get('igw_id')
        if vpc_id in result and igw_id:
            result[vpc_id]['internet_gateways'].append({'igw_id': igw_id})

    # Load EKS clusters
    eks_query = """
    MATCH (eks:EKSCluster)-[:MEMBER_OF_AWS_VPC]->(v:AWSVpc)
    WHERE v.vpcid IN $vpc_ids
    RETURN v.vpcid as vpc_id, eks.name as name, eks.arn as arn
    """

    eks_results = conn.run_query(eks_query, {"vpc_ids": vpc_ids})

    for record in eks_results:
        vpc_id = record.get('vpc_id')
        if vpc_id in result:
            result[vpc_id]['eks_clusters'].append({
                'name': record.get('name'),
                'arn': record.get('arn'),
            })

    # Load ECS clusters
    ecs_query = """
    MATCH (ecs:ECSCluster)-[:MEMBER_OF_AWS_VPC]->(v:AWSVpc)
    WHERE v.vpcid IN $vpc_ids
    RETURN v.vpcid as vpc_id, ecs.name as name, ecs.arn as arn
    """

    ecs_results = conn.run_query(ecs_query, {"vpc_ids": vpc_ids})

    for record in ecs_results:
        vpc_id = record.get('vpc_id')
        if vpc_id in result:
            result[vpc_id]['ecs_clusters'].append({
                'name': record.get('name'),
                'arn': record.get('arn'),
            })

    # Load VPC name from tags
    vpc_name_query = """
    MATCH (v:AWSVpc)-[:TAGGED]->(t:AWSTag)
    WHERE v.vpcid IN $vpc_ids AND t.key = 'Name'
    RETURN v.vpcid as vpc_id, t.value as name
    """

    vpc_name_results = conn.run_query(vpc_name_query, {"vpc_ids": vpc_ids})

    for record in vpc_name_results:
        vpc_id = record.get('vpc_id')
        name = record.get('name')
        if vpc_id in result and name:
            result[vpc_id]['vpc_name'] = name

    return result


def load_cartography_resource_overview_data(
    conn: Neo4jConnection,
    account_id: str
) -> Dict[str, Dict[str, List[Dict[str, Any]]]]:
    """Load resource overview data from Cartography Neo4j.

    Fetches all resources for an AWS account, organized by region.
    Returns a unified structure for generating resource overview markdown.

    Args:
        conn: Active Neo4j connection
        account_id: AWS Account ID to filter resources (e.g., "914269750698")

    Returns:
        Dict mapping region_name to resource types:
        {
            "us-east-1": {
                "instances": [...],
                "rds_instances": [...],
                "elasticache_clusters": [...],
                "nat_gateways": [...],
                "elastic_ips": [...],
                "load_balancers": [...],
                "s3_buckets": [...]  # global, not region-specific
            },
            ...
        }
    """
    if not conn or not conn.connected:
        return {}

    result: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}

    # =============================================================================
    # EC2 Instances
    # =============================================================================
    instance_query = """
    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(v:AWSVpc)<-[:MEMBER_OF_AWS_VPC]-(s:EC2Subnet)<-[:PART_OF_SUBNET]-(i:EC2Instance)
    OPTIONAL MATCH (i)-[:TAGGED]->(t:AWSTag {key: 'Name'})
    RETURN DISTINCT
        v.region as region,
        i.instanceid as resource_id,
        coalesce(t.value, i.instanceid) as resource_name,
        i.instancetype as resource_size,
        'EC2 Instance' as resource_type,
        i.state as state,
        s.subnet_id as subnet_id,
        v.vpcid as vpc_id
    ORDER BY region, resource_name
    """

    instance_results = conn.run_query(instance_query, {"account_id": account_id})

    for record in instance_results:
        region = record.get('region', 'unknown')
        if region not in result:
            result[region] = {
                "instances": [],
                "rds_instances": [],
                "elasticache_clusters": [],
                "elastic_ips": [],
                "load_balancers": [],
                "s3_buckets": [],
            }

        result[region]["instances"].append({
            'resource_id': record.get('resource_id'),
            'resource_name': record.get('resource_name'),
            'resource_size': record.get('resource_size'),
            'resource_type': record.get('resource_type'),
            'state': record.get('state'),
            'subnet_id': record.get('subnet_id'),
            'vpc_id': record.get('vpc_id'),
        })

    # =============================================================================
    # RDS Instances
    # =============================================================================
    rds_query = """
    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(r:RDSInstance)
    OPTIONAL MATCH (r)-[:TAGGED]->(t:AWSTag {key: 'Name'})
    WHERE r.region IS NOT NULL
    RETURN DISTINCT
        r.region as region,
        r.db_instance_identifier as resource_id,
        coalesce(t.value, r.db_instance_identifier) as resource_name,
        r.db_instance_class as resource_size,
        r.engine + ' Database' as resource_type
    ORDER BY region, resource_name
    """

    rds_results = conn.run_query(rds_query, {"account_id": account_id})

    for record in rds_results:
        region = record.get('region', 'unknown')
        if region not in result:
            result[region] = {
                "instances": [],
                "rds_instances": [],
                "elasticache_clusters": [],
                "elastic_ips": [],
                "load_balancers": [],
                "s3_buckets": [],
            }

        result[region]["rds_instances"].append({
            'resource_id': record.get('resource_id'),
            'resource_name': record.get('resource_name'),
            'resource_size': record.get('resource_size'),
            'resource_type': record.get('resource_type'),
        })

    # =============================================================================
    # ElastiCache Clusters
    # =============================================================================
    elasticache_query = """
    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(v:AWSVpc)<-[:MEMBER_OF_AWS_VPC]-(s:EC2Subnet)<-[:RESOURCE]-(c:ElasticacheCluster)
    OPTIONAL MATCH (c)-[:TAGGED]->(t:AWSTag {key: 'Name'})
    RETURN DISTINCT
        v.region as region,
        c.cache_cluster_id as resource_id,
        coalesce(t.value, c.cache_cluster_id) as resource_name,
        c.cache_node_type as resource_size,
        c.engine + ' Cluster' as resource_type,
        c.cache_cluster_status as state,
        v.vpcid as vpc_id
    ORDER BY region, resource_name
    """

    elasticache_results = conn.run_query(elasticache_query, {"account_id": account_id})

    for record in elasticache_results:
        region = record.get('region', 'unknown')
        if region not in result:
            result[region] = {
                "instances": [],
                "rds_instances": [],
                "elasticache_clusters": [],
                "elastic_ips": [],
                "load_balancers": [],
                "s3_buckets": [],
            }

        result[region]["elasticache_clusters"].append({
            'resource_id': record.get('resource_id'),
            'resource_name': record.get('resource_name'),
            'resource_size': record.get('resource_size'),
            'resource_type': record.get('resource_type'),
            'state': record.get('state'),
            'vpc_id': record.get('vpc_id'),
        })

    # =============================================================================
    # ECS Clusters
    # =============================================================================
    ecs_query = """
    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(ecs:ECSCluster)
    OPTIONAL MATCH (ecs)-[:MEMBER_OF_AWS_VPC]->(v:AWSVpc)
    OPTIONAL MATCH (ecs)-[:TAGGED]->(t:AWSTag {key: 'Name'})
    RETURN DISTINCT
        coalesce(v.region, 'unknown') as region,
        ecs.name as resource_id,
        coalesce(t.value, ecs.name) as resource_name,
        coalesce(ecs.status, 'ACTIVE') as resource_size,
        'ECS Cluster' as resource_type,
        v.vpcid as vpc_id
    ORDER BY region, resource_name
    """

    ecs_results = conn.run_query(ecs_query, {"account_id": account_id})

    for record in ecs_results:
        region = record.get('region', 'unknown')
        if region not in result:
            result[region] = {
                "instances": [],
                "rds_instances": [],
                "elasticache_clusters": [],
                "elastic_ips": [],
                "load_balancers": [],
                "s3_buckets": [],
            }

        result[region]["ecs_clusters"] = result[region].get("ecs_clusters", [])
        result[region]["ecs_clusters"].append({
            'resource_id': record.get('resource_id'),
            'resource_name': record.get('resource_name'),
            'resource_size': record.get('resource_size'),
            'resource_type': record.get('resource_type'),
            'vpc_id': record.get('vpc_id'),
        })

    # =============================================================================
    # NAT Gateways (found as EC2Route with nat_gateway_id)
    # =============================================================================
    nat_query = """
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

    nat_results = conn.run_query(nat_query, {"account_id": account_id})

    for record in nat_results:
        region = record.get('region', 'unknown')
        if region not in result:
            result[region] = {
                "instances": [],
                "rds_instances": [],
                "elasticache_clusters": [],
                "elastic_ips": [],
                "load_balancers": [],
                "s3_buckets": [],
            }

        result[region]["nat_gateways"] = result[region].get("nat_gateways", [])
        result[region]["nat_gateways"].append({
            'resource_id': record.get('resource_id'),
            'resource_name': record.get('resource_name'),
            'resource_size': record.get('resource_size'),
            'resource_type': record.get('resource_type'),
            'subnet_id': record.get('subnet_id'),
            'vpc_id': record.get('vpc_id'),
        })

    # =============================================================================
    # Elastic IPs
    # =============================================================================
    eip_query = """
    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(eip:ElasticIPAddress)
    WHERE eip.allocation_id IS NOT NULL
    OPTIONAL MATCH (eip)-[:TAGGED]->(t:AWSTag {key: 'Name'})
    OPTIONAL MATCH (i:EC2Instance)-[:ELASTIC_IP_ADDRESS]->(eip)
    RETURN DISTINCT
        coalesce(eip.region, 'global') as region,
        eip.allocation_id as resource_id,
        coalesce(t.value, eip.public_ip) as resource_name,
        eip.public_ip as resource_size,
        'Elastic IP' as resource_type,
        eip.domain as domain,
        i.instanceid as instance_id,
        eip.association_id as association_id
    ORDER BY region, resource_name
    """

    eip_results = conn.run_query(eip_query, {"account_id": account_id})

    for record in eip_results:
        region = record.get('region', 'unknown')
        if region not in result:
            result[region] = {
                "instances": [],
                "rds_instances": [],
                "elasticache_clusters": [],
                "elastic_ips": [],
                "load_balancers": [],
                "s3_buckets": [],
            }

        result[region]["elastic_ips"].append({
            'resource_id': record.get('resource_id'),
            'resource_name': record.get('resource_name'),
            'resource_size': record.get('resource_size'),
            'resource_type': record.get('resource_type'),
            'domain': record.get('domain'),
            'instance_id': record.get('instance_id'),
            'association_id': record.get('association_id'),
        })

    # =============================================================================
    # Load Balancers (ALB/NLB/Classic)
    # =============================================================================
    lb_query = """
    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(v:AWSVpc)
    // ALB/NLB (LoadBalancerV2)
    OPTIONAL MATCH (lbv2:LoadBalancerV2)-[:MEMBER_OF_AWS_VPC]->(v)
    OPTIONAL MATCH (lbv2)-[:TAGGED]->(tv2:AWSTag {key: 'Name'})
    // Classic ELB (same nodes have LoadBalancer label too)
    OPTIONAL MATCH (lb:LoadBalancer)-[:MEMBER_OF_AWS_VPC]->(v)
    OPTIONAL MATCH (lb)-[:TAGGED]->(t:AWSTag {key: 'Name'})
    RETURN DISTINCT
        v.region as region,
        coalesce(lbv2.arn, lb.arn) as resource_id,
        coalesce(tv2.value, t.value, lbv2.name, lb.name) as resource_name,
        coalesce(lbv2.type, 'network') as resource_size,
        coalesce(lbv2.type, 'network') + ' Load Balancer' as resource_type,
        lbv2.dnsname as dns_name,
        lb.dnsname as classic_dns,
        v.vpcid as vpc_id
    ORDER BY region, resource_name
    """

    lb_results = conn.run_query(lb_query, {"account_id": account_id})

    for record in lb_results:
        region = record.get('region', 'unknown')
        resource_id = record.get('resource_id')

        # Skip if no resource ID (missing data)
        if not resource_id or resource_id == 'None':
            continue

        if region not in result:
            result[region] = {
                "instances": [],
                "rds_instances": [],
                "elasticache_clusters": [],
                "elastic_ips": [],
                "load_balancers": [],
                "s3_buckets": [],
            }

        lb_type = record.get('resource_size', 'network')
        dns_name = record.get('dns_name') or record.get('classic_dns')

        result[region]["load_balancers"].append({
            'resource_id': resource_id,
            'resource_name': record.get('resource_name') or resource_id,
            'resource_size': lb_type,
            'resource_type': record.get('resource_type'),
            'dns_name': dns_name,
            'vpc_id': record.get('vpc_id'),
        })

    # =============================================================================
    # S3 Buckets (account-level, not region-specific)
    # =============================================================================
    s3_query = """
    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(b:S3Bucket)
    OPTIONAL MATCH (b)-[:TAGGED]->(t:AWSTag {key: 'Name'})
    RETURN DISTINCT
        b.name as resource_id,
        coalesce(t.value, b.name) as resource_name,
        '' as resource_size,
        'S3 Bucket' as resource_type,
        b.region as bucket_region
    ORDER BY resource_name
    """

    s3_results = conn.run_query(s3_query, {"account_id": account_id})

    # S3 buckets are global; add to all regions or create a 'global' entry
    for record in s3_results:
        bucket_region = record.get('bucket_region', 'global')
        if bucket_region not in result:
            result[bucket_region] = {
                "instances": [],
                "rds_instances": [],
                "elasticache_clusters": [],
                "nat_gateways": [],
                "elastic_ips": [],
                "load_balancers": [],
                "s3_buckets": [],
            }

        result[bucket_region]["s3_buckets"].append({
            'resource_id': record.get('resource_id'),
            'resource_name': record.get('resource_name'),
            'resource_size': record.get('resource_size'),
            'resource_type': record.get('resource_type'),
            'bucket_region': record.get('bucket_region'),
        })

    return result


# =============================================================================
# ECS Cluster Enhancement Functions
# =============================================================================

def load_cartography_ecs_services(
    conn: Neo4jConnection,
    cluster_name: str
) -> Dict[str, ECSService]:
    """Load ECS services for a specific cluster from Cartography Neo4j.

    Args:
        conn: Active Neo4j connection
        cluster_name: Name of ECS cluster

    Returns:
        Dict mapping service_name to ECSService object
    """
    if not conn or not conn.connected:
        return {}

    query = """
    MATCH (c:ECSCluster {name: $cluster_name})
    OPTIONAL MATCH (c)-[:HAS_TASK]->(t:ECSTask)<-[:HAS_TASK]-(s:ECSService)
    RETURN DISTINCT
        s.arn as service_arn,
        s.name as service_name,
        c.arn as cluster_arn,
        c.name as cluster_name,
        s.desired_count as desired_count,
        s.running_count as running_count,
        s.pending_count as pending_count,
        s.launch_type as launch_type,
        s.task_definition as task_definition,
        s.created_at as created_at,
        s.status as status,
        s.role_arn as role_arn
    """

    results = conn.run_query(query, {"cluster_name": cluster_name})
    services = {}

    for record in results:
        service_name = record.get('service_name')
        if service_name:
            service = ECSService(
                service_arn=record.get('service_arn', ''),
                service_name=service_name,
                cluster_arn=record.get('cluster_arn', ''),
                cluster_name=record.get('cluster_name', ''),
                desired_count=record.get('desired_count', 0),
                running_count=record.get('running_count', 0),
                pending_count=record.get('pending_count', 0),
                launch_type=record.get('launch_type', 'EC2'),
                task_definition=record.get('task_definition', ''),
                created_at=record.get('created_at', ''),
                status=record.get('status', 'ACTIVE'),
                role_arn=record.get('role_arn', '')
            )
            services[service_name] = service

    logger.info(f"Loaded {len(services)} ECS services for cluster {cluster_name}")
    return services


def load_cartography_ecs_containers(
    conn: Neo4jConnection,
    cluster_name: str
) -> Dict[str, ECSContainer]:
    """Load ECS containers for a cluster from Cartography Neo4j.

    Traverses: ECSCluster -> ECSService -> ECSTask -> ECSContainer

    Args:
        conn: Active Neo4j connection
        cluster_name: Name of ECS cluster

    Returns:
        Dict mapping container_name to ECSContainer object
    """
    if not conn or not conn.connected:
        return {}

    # Query for containers with their parent services and load balancers
    query = """
    MATCH (c:ECSCluster {name: $cluster_name})
    OPTIONAL MATCH (c)-[:HAS_TASK]->(t:ECSTask)<-[:HAS_TASK]-(s:ECSService)
    OPTIONAL MATCH (s)-[:HAS_TASK]->(t2:ECSTask)
    OPTIONAL MATCH (t2)-[:HAS_CONTAINER]->(container:ECSContainer)
    OPTIONAL MATCH (lb:LoadBalancerV2)-[:EXPOSE]->(container)
    RETURN DISTINCT
        container.name as container_name,
        s.name as service_name,
        collect(DISTINCT lb.name) as load_balancers
    """

    results = conn.run_query(query, {"cluster_name": cluster_name})
    containers = {}

    for record in results:
        container_name = record.get('container_name')
        if container_name:
            container = ECSContainer(
                container_name=container_name,
                service_name=record.get('service_name', ''),
                load_balancers=record.get('load_balancers', [])
            )
            containers[container_name] = container

    logger.info(f"Loaded {len(containers)} ECS containers for cluster {cluster_name}")
    return containers


def load_cartography_load_balancers_for_cluster(
    conn: Neo4jConnection,
    cluster_name: str
) -> Dict[str, AWSLoadBalancer]:
    """Load load balancers that expose containers in a specific ECS cluster.

    Finds LoadBalancerV2 nodes that have EXPOSE relationships to ECS containers
    that belong to services in specified cluster.

    Args:
        conn: Active Neo4j connection
        cluster_name: Name of ECS cluster

    Returns:
        Dict mapping load_balancer_name to AWSLoadBalancer object
    """
    if not conn or not conn.connected:
        return {}

    query = """
    MATCH (c:ECSCluster {name: $cluster_name})
    OPTIONAL MATCH (c)-[:HAS_TASK]->(t:ECSTask)<-[:HAS_TASK]-(s:ECSService)
    OPTIONAL MATCH (s)-[:HAS_TASK]->(t2:ECSTask)
    OPTIONAL MATCH (t2)-[:HAS_CONTAINER]->(container:ECSContainer)
    MATCH (lb:LoadBalancerV2)-[:EXPOSE]->(container)
    OPTIONAL MATCH (lb)-[:MEMBER_OF_AWS_VPC]->(v:AWSVpc)
    OPTIONAL MATCH (lb)-[:SUBNET]->(s:EC2Subnet)
    RETURN DISTINCT
        lb.arn as arn,
        lb.name as name,
        lb.dnsname as dns_name,
        lb.type as lb_type,
        lb.scheme as scheme,
        v.vpcid as vpc_id,
        collect(DISTINCT s.subnet_id) as subnet_ids
    """

    results = conn.run_query(query, {"cluster_name": cluster_name})
    load_balancers = {}

    for record in results:
        name = record.get('name')
        if name:
            lb = AWSLoadBalancer(
                arn=record.get('arn', ''),
                name=name,
                dns_name=record.get('dns_name', ''),
                lb_type=record.get('lb_type', 'network'),
                vpc_id=record.get('vpc_id', ''),
                subnet_ids=record.get('subnet_ids', []),
                registered_instances=[]  # ECS containers, not instances
            )
            load_balancers[name] = lb

    logger.info(f"Loaded {len(load_balancers)} load balancers for cluster {cluster_name}")
    return load_balancers


def load_cartography_ecs_cluster_enhanced(
    conn: Neo4jConnection,
    cluster_name: str
) -> Optional[ECSClusterEnhanced]:
    """Load enhanced ECS cluster data with services, containers, and load balancers.

    Combines basic cluster information with detailed services, containers,
    and load balancer data for comprehensive documentation.

    Args:
        conn: Active Neo4j connection
        cluster_name: Name of ECS cluster

    Returns:
        ECSClusterEnhanced object with all cluster data, or None if not found
    """
    if not conn or not conn.connected:
        return None

    # First, get basic cluster information
    cluster_query = """
    MATCH (ecs:ECSCluster {name: $cluster_name})
    OPTIONAL MATCH (ecs)-[:MEMBER_OF_AWS_VPC]->(v:AWSVpc)
    RETURN
        ecs.arn as cluster_arn,
        ecs.name as cluster_name,
        ecs.status as status,
        v.vpcid as vpc_id
    """

    cluster_results = conn.run_query(cluster_query, {"cluster_name": cluster_name})
    if not cluster_results:
        return None

    cluster_record = cluster_results[0]

    # Load services, containers, and load balancers
    services = load_cartography_ecs_services(conn, cluster_name)
    containers = load_cartography_ecs_containers(conn, cluster_name)
    load_balancers = load_cartography_load_balancers_for_cluster(conn, cluster_name)

    # Enrich services with load balancer information
    for service_name, service in services.items():
        # Find containers belonging to this service
        service_containers = [
            container for container in containers.values()
            if container.service_name == service_name
        ]
        # Collect load balancers from containers
        service_lbs = set()
        for container in service_containers:
            service_lbs.update(container.load_balancers)
        service.load_balancers = list(service_lbs)

    # Build enhanced cluster object
    enhanced_cluster = ECSClusterEnhanced(
        cluster_arn=cluster_record.get('cluster_arn', ''),
        cluster_name=cluster_record.get('cluster_name', ''),
        status=cluster_record.get('status', 'ACTIVE'),
        vpc_id=cluster_record.get('vpc_id'),
        services=services,
        containers=containers,
        load_balancers=load_balancers
    )

    logger.info(f"Loaded enhanced ECS cluster {cluster_name} with {len(services)} services, "
                f"{len(containers)} containers, {len(load_balancers)} load balancers")
    return enhanced_cluster


# =============================================================================
# High-level 4+1 view (highlevel_4p1 renderer)
#
# Selects resources by Environment + Project tags (:TAGGED -> :AWSTag). Robust
# to Cartography schema variance (constitution V): unions Database|RDSInstance
# and AWSLoadBalancerV2|LoadBalancerV2 labels, resolves the no-TargetGroup
# LB->compute hop, and recovers EC2 via ASG name (they carry no Environment tag).
# =============================================================================

def _fetch_hl_vpc_igw(
    conn: Neo4jConnection, query: str, env: str, project: str
) -> tuple[Optional[VPC], List[InternetGateway], str]:
    """Fetch the tagged VPC + attached Internet Gateways for an env.

    Returns ``(vpc, igws, region)`` where region is taken from the VPC record.
    """
    rows = conn.run_query(query, {"env": env, "project": project})
    if not rows or not rows[0].get("vpc_id"):
        return None, [], ""
    first = rows[0]
    vpc = VPC(vpc_id=first["vpc_id"], cidr_block=first.get("cidr") or "")
    igws: List[InternetGateway] = []
    for row in rows:
        for igw_id in (row.get("igw_ids") or []):
            if igw_id and not any(g.igw_id == igw_id for g in igws):
                igws.append(InternetGateway(igw_id=igw_id))
    return vpc, igws, first.get("region") or ""


def _fetch_hl_databases(conn: Neo4jConnection, query: str, env: str, project: str) -> List[RDSDatabase]:
    """Fetch RDS databases (union Database|RDSInstance label) for an env."""
    rows = conn.run_query(query, {"env": env, "project": project})
    return [
        RDSDatabase(
            db_instance_id=r.get("identifier") or "",
            db_name=r.get("identifier") or "",
            engine=r.get("engine") or "",
            engine_version="",
            instance_type="",
            vpc_id="",
            endpoint=r.get("endpoint") or "",
        )
        for r in rows
        if r.get("identifier")
    ]


def _fetch_hl_load_balancers(conn: Neo4jConnection, query: str, env: str, project: str) -> List[AWSLoadBalancer]:
    """Fetch load balancers + their EC2 target ids (no TargetGroup node)."""
    rows = conn.run_query(query, {"env": env, "project": project})
    return [
        AWSLoadBalancer(
            arn="",
            name=r.get("name") or "",
            dns_name=r.get("dns_name") or "",
            lb_type=r.get("lb_type") or "network",
            registered_instances=[t for t in (r.get("target_ids") or []) if t],
        )
        for r in rows
        if r.get("name")
    ]


def _fetch_hl_asgs(conn: Neo4jConnection, query: str, env: str, project: str) -> List[AutoScalingGroup]:
    """Fetch ASGs (matched by name prefix) with project-filtered member EC2."""
    rows = conn.run_query(query, {"env": env})
    grouped: Dict[str, List[EC2Instance]] = {}
    for r in rows:
        if not r.get("asg"):
            continue
        member_project = r.get("project")
        if member_project and member_project != project:
            continue  # FR-003: same Environment AND Project
        ec2 = _row_to_ec2(r)
        if ec2.state == "terminated":
            continue  # FR-014: exclude terminal/stale, keep active+stopped
        grouped.setdefault(r["asg"], []).append(ec2)
    return [AutoScalingGroup(name=name, members=members)
            for name, members in grouped.items() if members]


def _fetch_hl_standalone(conn: Neo4jConnection, query: str, env: str, project: str) -> List[EC2Instance]:
    """Fetch non-ASG EC2 instances in the env (recovered via Name/Environment tag)."""
    rows = conn.run_query(query, {"env": env, "project": project})
    instances = [_row_to_ec2(r) for r in rows if r.get("instance_id")]
    return [ec2 for ec2 in instances if ec2.state != "terminated"]  # FR-014


def _row_to_ec2(row: Dict[str, Any]) -> EC2Instance:
    """Convert a query row to a unified EC2Instance (Name tag stored in tags)."""
    name = row.get("name") or ""
    tags = {"Name": name} if name else {}
    return EC2Instance(
        instance_id=row.get("instance_id") or "",
        instance_type=row.get("instance_type") or "",
        state=row.get("state") or "",
        vpc_id="",
        subnet_id="",
        tags=tags,
    )


def load_highlevel_view(
    conn: Optional[Neo4jConnection],
    env: str,
    project: str,
    region: Optional[str] = None,
) -> EnvironmentOverview:
    """Assemble the high-level view of one Environment from the Cartography graph.

    Returns an EnvironmentOverview (possibly empty) with found_counts populated.
    If the connection is unavailable, returns an empty overview with a note.
    """
    from .neo4j_queries import (
        HIGHLEVEL_ASG_QUERY,
        HIGHLEVEL_DATABASE_QUERY,
        HIGHLEVEL_LOADBALANCER_QUERY,
        HIGHLEVEL_STANDALONE_QUERY,
        HIGHLEVEL_VPC_IGW_QUERY,
    )

    if not conn or not conn.connected:
        return EnvironmentOverview(
            environment=env, project=project, region=region or "",
            notes=["Neo4j connection unavailable; high-level view requires the graph"],
        )

    vpc, igws, vpc_region = _fetch_hl_vpc_igw(conn, HIGHLEVEL_VPC_IGW_QUERY, env, project)
    databases = _fetch_hl_databases(conn, HIGHLEVEL_DATABASE_QUERY, env, project)
    load_balancers = _fetch_hl_load_balancers(conn, HIGHLEVEL_LOADBALANCER_QUERY, env, project)
    asgs = _fetch_hl_asgs(conn, HIGHLEVEL_ASG_QUERY, env, project)
    standalone = _fetch_hl_standalone(conn, HIGHLEVEL_STANDALONE_QUERY, env, project)

    found_counts = {
        "vpc": 1 if vpc else 0,
        "internet_gateways": len(igws),
        "load_balancers": len(load_balancers),
        "autoscaling_groups": len(asgs),
        "asg_members": sum(len(a.members) for a in asgs),
        "standalone_instances": len(standalone),
        "databases": len(databases),
    }
    derived_region = vpc_region or region or ""

    return EnvironmentOverview(
        environment=env,
        project=project,
        region=derived_region,
        vpc=vpc,
        internet_gateways=igws,
        load_balancers=load_balancers,
        autoscaling_groups=asgs,
        standalone_instances=standalone,
        databases=databases,
        found_counts=found_counts,
    )
