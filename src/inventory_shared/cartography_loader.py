# inventory_shared/cartography_loader.py
"""
Cartography Neo4j data loader.

Loads AWS resource data from Cartography's Neo4j database.
"""

import logging
from typing import Any, Dict, List, Optional

from .models import EKSCluster, EC2Instance, AWSLoadBalancer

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

    def __init__(self, uri: str = "bolt://localhost:7687"):
        self.uri = uri
        self.driver = None
        self.connected = False

    def connect(self) -> bool:
        """Attempt to connect to Neo4j. Returns True if successful."""
        if not NEO4J_AVAILABLE:
            logger.warning("Cannot connect: neo4j package not installed")
            return False

        try:
            self.driver = GraphDatabase.driver(self.uri)
            # Test connection
            self.driver.verify_connectivity()
            self.connected = True
            logger.info(f"Connected to Neo4j at {self.uri}")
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

    def run_query(self, query: str, params: Dict[str, Any] | None = None) -> List[Dict[str, Any]]:
        """Run a Cypher query and return results as list of dicts."""
        if not self.connected or not self.driver:
            return []

        try:
            with self.driver.session() as session:
                result = session.run(query, params or {})
                return [record.data() for record in result]
        except Exception as e:
            logger.error(f"Neo4j query error: {e}")
            return []


def connect_to_neo4j(uri: str = "bolt://localhost:7687") -> Optional[Neo4jConnection]:
    """Create and return a Neo4j connection.

    Returns None if:
    - NEO4J_ENABLED is False (--no-neo4j flag was used)
    - neo4j package is unavailable
    - Connection fails

    Args:
        uri: Neo4j connection URI

    Returns:
        Neo4jConnection object if successful, None otherwise
    """
    if not NEO4J_ENABLED:
        logger.info("Neo4j integration disabled by --no-neo4j flag")
        return None

    if not NEO4J_AVAILABLE:
        logger.warning("Cannot connect: neo4j package not installed")
        return None

    conn = Neo4jConnection(uri)
    if conn.connect():
        return conn
    return None


def disable_neo4j() -> None:
    """Disable Neo4j integration (called when --no-neo4j flag is used)."""
    global NEO4J_ENABLED
    NEO4J_ENABLED = False
    logger.info("Neo4j integration disabled")


def load_eks_clusters(conn: Neo4jConnection, account_id: str) -> Dict[str, EKSCluster]:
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


def load_instances_with_roles(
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


def get_instance_iam_roles(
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


def query_load_balancers(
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


def query_all_instance_load_balancers(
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
        lbs = query_load_balancers(conn, instance_id)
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


def load_instance_details(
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
