# inventory_shared/loader.py
"""
Data loader and merger for CloudMapper and Cartography data.

Provides unified access to AWS inventory data from multiple sources.
"""

import logging
from pathlib import Path
from typing import Optional

from .models import AccountData
from .cloudmapper_loader import (
    load_cloudmapper_vpcs, load_cloudmapper_subnets, load_cloudmapper_security_groups,
    load_cloudmapper_instances, load_cloudmapper_ecs_clusters, load_cloudmapper_ecs_services
)
from .cartography_loader import (
    connect_to_neo4j,
    load_cartography_eks_clusters,
    load_cartography_ecs_clusters,
    load_cartography_instances_with_roles
)

logger = logging.getLogger(__name__)


def load_account_data(
    account_name: str,
    account_dir: Path,
    use_neo4j: bool = True,
    neo4j_uri: str | None = None,
    neo4j_database: str | None = None,
    neo4j_username: str | None = None,
    neo4j_password: str | None = None,
    region: str = "us-east-1"
) -> AccountData:
    """Load all account data from CloudMapper and optionally Cartography.

    Args:
        account_name: Name of the account
        account_dir: Path to account-data directory
        use_neo4j: Whether to attempt Cartography Neo4j connection
        neo4j_uri: Neo4j connection URI (optional, uses config.json if None)
        neo4j_database: Neo4j database name (optional, uses config.json if None)
        neo4j_username: Neo4j username (optional, uses config.json if None)
        neo4j_password: Neo4j password (optional, uses config.json if None)
        region: AWS region to load data for

    Returns:
        AccountData container with all loaded resources
    """
    account_dir = Path(account_dir)
    data_dir = account_dir / region

    if not data_dir.exists():
        logger.error(f"Account data directory not found: {data_dir}")
        return AccountData(account_name=account_name, account_id="")

    # Load CloudMapper data
    logger.info(f"Loading CloudMapper data for {account_name} from {data_dir}")

    account_data = AccountData(
        account_name=account_name,
        account_id=_extract_account_id(account_dir)
    )

    # Load foundational networking data
    account_data.vpcs = load_cloudmapper_vpcs(account_dir, region)
    account_data.subnets = load_cloudmapper_subnets(account_dir, region)
    account_data.security_groups = load_cloudmapper_security_groups(account_dir, region)

    # Load compute resources
    account_data.instances = load_cloudmapper_instances(account_dir, region)
    account_data.ecs_clusters = load_cloudmapper_ecs_clusters(account_dir, region)
    # Note: ECS services from CloudMapper are not merged with clusters
    # They are separate resources that can be rendered separately

    # Build indexes for efficient lookups
    account_data.build_indexes()

    # Load Cartography data if available and requested
    if use_neo4j:
        if neo4j_uri is None:
            from .config_loader import get_account_neo4j_config
            neo4j_config = get_account_neo4j_config(account_name)
            conn = connect_to_neo4j(
                uri=neo4j_config.uri,
                database=neo4j_config.database,
                username=neo4j_config.username,
                password=neo4j_config.password
            )
        else:
            conn = connect_to_neo4j(
                uri=neo4j_uri,
                database=neo4j_database or "neo4j",
                username=neo4j_username or "",
                password=neo4j_password or ""
            )

        if conn:
            try:
                # Load EKS clusters (only available from Cartography)
                account_data.eks_clusters = load_cartography_eks_clusters(
                    conn, account_data.account_id
                )

                # Merge ECS clusters from Neo4j with CloudMapper data
                neo4j_ecs = load_cartography_ecs_clusters(conn, account_data.account_id, region)
                for cluster_name, cluster in neo4j_ecs.items():
                    if cluster_name not in account_data.ecs_clusters:
                        account_data.ecs_clusters[cluster_name] = cluster
                    else:
                        # Merge: enrich existing cluster with VPC ID from Neo4j if not set
                        if not account_data.ecs_clusters[cluster_name].vpc_id and cluster.vpc_id:
                            account_data.ecs_clusters[cluster_name].vpc_id = cluster.vpc_id
                if neo4j_ecs:
                    logger.info(f"Merged {len(neo4j_ecs)} ECS clusters from Neo4j")

                # Enrich instances with IAM roles
                load_cartography_instances_with_roles(
                    conn, account_data.account_id, account_data.instances
                )

                # If no instances from CloudMapper, try loading from Neo4j
                if not account_data.instances:
                    logger.info("No instances from CloudMapper, loading from Neo4j...")
                    account_data.instances = _load_instances_from_neo4j(
                        conn, account_data.account_id, region
                    )
                    account_data.build_indexes()

                logger.info("Cartography data loaded successfully")
            finally:
                conn.close()
        else:
            logger.info("Cartography unavailable, using CloudMapper data only")

    return account_data


def enrich_with_cartography(
    cloudmapper_data: AccountData,
    neo4j_uri: str | None = None,
    neo4j_database: str | None = None,
    neo4j_username: str | None = None,
    neo4j_password: str | None = None
) -> AccountData:
    """Enrich existing CloudMapper data with Cartography relationships.

    Args:
        cloudmapper_data: Existing AccountData from CloudMapper
        neo4j_uri: Neo4j connection URI (optional, uses config.json if None)
        neo4j_database: Neo4j database name (optional, uses config.json if None)
        neo4j_username: Neo4j username (optional, uses config.json if None)
        neo4j_password: Neo4j password (optional, uses config.json if None)

    Returns:
        Enriched AccountData with Cartography additions
    """
    if neo4j_uri is None:
        from .config_loader import get_account_neo4j_config
        neo4j_config = get_account_neo4j_config(cloudmapper_data.account_name)
        conn = connect_to_neo4j(
            uri=neo4j_config.uri,
            database=neo4j_config.database,
            username=neo4j_config.username,
            password=neo4j_config.password
        )
    else:
        conn = connect_to_neo4j(
            uri=neo4j_uri,
            database=neo4j_database or "neo4j",
            username=neo4j_username or "",
            password=neo4j_password or ""
        )

    if not conn:
        return cloudmapper_data

    try:
        cloudmapper_data.eks_clusters = load_cartography_eks_clusters(
            conn, cloudmapper_data.account_id
        )

        load_cartography_instances_with_roles(
            conn, cloudmapper_data.account_id, cloudmapper_data.instances
        )

        return cloudmapper_data
    finally:
        conn.close()


def _load_instances_from_neo4j(
    conn,
    account_id: str,
    region: str
) -> dict:
    """Load EC2 instances from Neo4j for a specific region.

    Args:
        conn: Active Neo4j connection
        account_id: AWS Account ID
        region: AWS region to filter instances

    Returns:
        Dict mapping instance_id to EC2Instance
    """
    from .models import EC2Instance

    query = """
    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(v:AWSVpc)<-[:MEMBER_OF_AWS_VPC]-(s:EC2Subnet)<-[:PART_OF_SUBNET]-(i:EC2Instance)
    WHERE v.region = $region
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

    results = conn.run_query(query, {"account_id": account_id, "region": region})
    instances = {}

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

        instance = EC2Instance(
            instance_id=instance_id,
            instance_type=record.get('instance_type', ''),
            state=record.get('state', ''),
            vpc_id=record.get('vpc_id', ''),
            subnet_id=record.get('subnet_id', ''),
            private_ip=record.get('private_ip'),
            public_ip=record.get('public_ip'),
            security_groups=record.get('security_groups', []),
            tags=tags_dict,
        )
        instances[instance_id] = instance

    logger.info(f"Loaded {len(instances)} instances from Neo4j for region {region}")
    return instances


def _extract_account_id(account_dir: Path) -> str:
    """Extract account ID from CloudMapper data.

    Tries multiple sources to find the AWS account ID.
    """
    # Try STS caller identity
    sts_file = account_dir / "us-east-1" / "sts-get-caller-identity.json"
    if sts_file.exists():
        try:
            import json
            with open(sts_file) as f:
                data = json.load(f)
                return data.get("Account", "")
        except Exception:
            pass

    # Try from config.json
    config_file = account_dir.parent / "config.json"
    if config_file.exists():
        try:
            import json
            with open(config_file) as f:
                data = json.load(f)
                for acct in data.get("accounts", []):
                    if acct.get("name") == account_dir.name:
                        return acct.get("id", "")
        except Exception:
            pass

    return ""
