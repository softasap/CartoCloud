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


# =============================================================================
# High-level 4+1 environments (highlevel_4p1 renderer, FR-013 / US2)
#
# Environments are declared PER ACCOUNT — nested under each accounts[] entry's
# "environments" key — because they are not shared across accounts (each env
# belongs to exactly one account: its Neo4j source + account-data path). Each
# entry carries name/region/project; the account is the parent (implicit).
# =============================================================================

@dataclass(frozen=True)
class HighlevelEnvironment:
    """A declared high-level-4p1 environment (nested under an account)."""
    name: str      # Environment tag value (also <environment> in output filename)
    region: str    # AWS region scoping the graph query
    account: str   # parent account name (config["accounts"][].name) — implicit
    project: str   # Project tag value (also <project> in output filename)


class ConfigError(Exception):
    """Raised when config.json is malformed for the highlevel_4p1 renderer."""


def get_highlevel_environments(
    account_name: str | None = None,
    config_path: Optional[Path] = None,
) -> list[HighlevelEnvironment]:
    """Parse the per-account `environments` of config.json (FR-013).

    Environments are nested under each account in ``accounts[]`` (not a shared
    top-level section). When ``account_name`` is given, only that account's
    environments are returned (empty list if the account is absent or has none);
    when omitted, environments across all accounts are returned (flattened,
    each tagged with its parent account).

    Raises ConfigError on a malformed entry or a duplicate (name, project)
    within a single account.
    """
    config = load_config(config_path or Path(__file__).parent.parent.parent / "config.json")
    envs: list[HighlevelEnvironment] = []
    for account in config.get("accounts", []):
        acct_name = account.get("name")
        if not acct_name:
            continue
        if account_name is not None and acct_name != account_name:
            continue
        envs.extend(_parse_account_environments(acct_name, account.get("environments") or []))
    return envs


def _parse_account_environments(
    account_name: str, raw: list,
) -> list[HighlevelEnvironment]:
    """Validate + build environments for one account (per-account dedup)."""
    seen: set[tuple[str, str]] = set()
    envs: list[HighlevelEnvironment] = []
    for i, entry in enumerate(raw):
        name = entry.get("name")
        project = entry.get("project")
        region = entry.get("region")
        missing = [k for k, v in (("name", name), ("project", project),
                                  ("region", region)) if not v]
        if missing:
            raise ConfigError(
                f"accounts['{account_name}'].environments[{i}] missing required field(s): "
                f"{', '.join(missing)}"
            )
        key = (name, project)
        if key in seen:
            raise ConfigError(
                f"duplicate environment (name='{name}', project='{project}') "
                f"in account '{account_name}'"
            )
        seen.add(key)
        envs.append(HighlevelEnvironment(
            name=name, region=region, account=account_name, project=project,
        ))
    return envs
