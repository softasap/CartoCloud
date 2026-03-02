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
    load_vpcs, load_subnets, load_security_groups, load_instances,
    load_ecs_clusters, load_ecs_services
)
from .cartography_loader import (
    connect_to_neo4j, load_eks_clusters, load_instances_with_roles
)

logger = logging.getLogger(__name__)


def load_account_data(
    account_name: str,
    account_dir: Path,
    use_neo4j: bool = True,
    neo4j_uri: str = "bolt://localhost:7687",
    region: str = "us-east-1"
) -> AccountData:
    """Load all account data from CloudMapper and optionally Cartography.

    Args:
        account_name: Name of the account
        account_dir: Path to account-data directory
        use_neo4j: Whether to attempt Cartography Neo4j connection
        neo4j_uri: Neo4j connection URI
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
    account_data.vpcs = load_vpcs(account_dir, region)
    account_data.subnets = load_subnets(account_dir, region)
    account_data.security_groups = load_security_groups(account_dir, region)

    # Load compute resources
    account_data.instances = load_instances(account_dir, region)
    account_data.ecs_clusters = load_ecs_clusters(account_dir, region)
    account_data.ecs_clusters.update(load_ecs_services(account_dir, region))

    # Build indexes for efficient lookups
    account_data.build_indexes()

    # Load Cartography data if available and requested
    if use_neo4j:
        conn = connect_to_neo4j(neo4j_uri)
        if conn:
            try:
                # Load EKS clusters (only available from Cartography)
                account_data.eks_clusters = load_eks_clusters(
                    conn, account_data.account_id
                )

                # Enrich instances with IAM roles
                load_instances_with_roles(
                    conn, account_data.account_id, account_data.instances
                )

                logger.info("Cartography data loaded successfully")
            finally:
                conn.close()
        else:
            logger.info("Cartography unavailable, using CloudMapper data only")

    return account_data


def enrich_with_cartography(
    cloudmapper_data: AccountData,
    neo4j_uri: str = "bolt://localhost:7687"
) -> AccountData:
    """Enrich existing CloudMapper data with Cartography relationships.

    Args:
        cloudmapper_data: Existing AccountData from CloudMapper
        neo4j_uri: Neo4j connection URI

    Returns:
        Enriched AccountData with Cartography additions
    """
    conn = connect_to_neo4j(neo4j_uri)
    if not conn:
        return cloudmapper_data

    try:
        # Add EKS clusters
        cloudmapper_data.eks_clusters = load_eks_clusters(
            conn, cloudmapper_data.account_id
        )

        # Enrich instances with IAM roles
        load_instances_with_roles(
            conn, cloudmapper_data.account_id, cloudmapper_data.instances
        )

        return cloudmapper_data
    finally:
        conn.close()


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
