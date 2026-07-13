from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Dict, Any, Optional
import json
import logging

logger = logging.getLogger(__name__)


@dataclass
class Neo4jConfig:
    """Neo4j connection configuration."""
    uri: str
    database: str = "neo4j"
    username: str = ""
    password: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def load_config(config_path: Path) -> Dict[str, Any]:
    """Load config.json from repository root."""
    if not config_path.exists():
        logger.warning(f"Config file not found: {config_path}")
        return {"accounts": [], "neo4j": {}}

    with open(config_path) as f:
        return json.load(f)


def get_account_neo4j_config(account_name: str, config_path: Optional[Path] = None) -> Neo4jConfig:
    """Get Neo4j configuration for a specific account.

    Priority order:
    1. Account-specific neo4j config in config.json
    2. Global default neo4j config in config.json
    3. Hardcoded defaults (bolt://localhost:7687, neo4j)

    Args:
        account_name: Account name to look up
        config_path: Path to config.json (defaults to repo root)

    Returns:
        Neo4jConfig object with connection parameters
    """
    if config_path is None:
        config_path = Path(__file__).parent.parent.parent / "config.json"

    config = load_config(config_path)

    for account in config.get("accounts", []):
        if account.get("name") == account_name:
            account_neo4j = account.get("neo4j", {})
            if account_neo4j:
                return Neo4jConfig(
                    uri=account_neo4j.get("uri", "bolt://localhost:7687"),
                    database=account_neo4j.get("database", "neo4j"),
                    username=account_neo4j.get("username", ""),
                    password=account_neo4j.get("password", "")
                )

    global_neo4j = config.get("neo4j", {})
    return Neo4jConfig(
        uri=global_neo4j.get("default_uri", "bolt://localhost:7687"),
        database=global_neo4j.get("default_database", "neo4j"),
        username=global_neo4j.get("default_username", ""),
        password=global_neo4j.get("default_password", "")
    )


def get_account_info(account_name: str, config_path: Optional[Path] = None) -> tuple[str, str]:
    """Get account ID and display name from config.json.

    Args:
        account_name: Account name from --account argument
        config_path: Path to config.json (defaults to repo root)

    Returns:
        Tuple of (account_id, account_display_name)
    """
    config = load_config(config_path or Path(__file__).parent.parent.parent / "config.json")

    for account in config.get("accounts", []):
        if account.get("name") == account_name:
            account_id = account.get("id", "")
            return account_id, account_name

    logger.warning(f"Account '{account_name}' not found in config.json")
    return "", account_name
