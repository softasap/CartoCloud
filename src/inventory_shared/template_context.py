# inventory_shared/template_context.py
"""
Jinja2 template rendering context and utilities for AWS inventory documentation.

Provides template environment setup, filters, context builders, and rendering
functions for generating markdown documentation and diagrams.
"""

import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from jinja2 import (
    Environment,
    FileSystemLoader,
    select_autoescape,
    StrictUndefined,
)

logger = logging.getLogger(__name__)

# Import models for type annotations
from .models import (
    VPC, Subnet, SecurityGroup, EC2Instance,
    AWSOrganization, AWSAccount,
    AWSLoadBalancer, RouteTable, NATGateway, InternetGateway,
    RDSDatabase, ElastiCacheCluster, VPCContext,
    EnvironmentOverview,
)
from .cloudmapper_loader import parse_organization_data
from .loader import load_account_data

# Import diagram generators
from .diagrams import (
    generate_organization_plantuml,
    generate_organization_mermaid,
    generate_vpc_plantuml,
    generate_vpc_mermaid,
    generate_instance_plantuml,
    generate_instance_mermaid,
)
from .diagrams.vpc import generate_vpc_overview_plantuml, generate_vpc_overview_mermaid


# =============================================================================
# Jinja2 Environment Setup
# =============================================================================

def get_template_env(templates_dir: Optional[Path] = None) -> Environment:
    """Create and configure Jinja2 environment.

    Args:
        templates_dir: Path to templates directory. Defaults to repo root templates/.

    Returns:
        Configured Jinja2 Environment
    """
    if templates_dir is None:
        # Default to templates/ at repository root
        templates_dir = Path(__file__).parent.parent.parent / "templates"

    if not templates_dir.exists():
        raise FileNotFoundError(f"Templates directory not found: {templates_dir}")

    env = Environment(
        loader=FileSystemLoader(templates_dir),
        autoescape=select_autoescape(),
        undefined=StrictUndefined,
        trim_blocks=True,
        lstrip_blocks=True,
    )

    # Register custom filters
    env.filters['format_date'] = _format_date_filter
    env.filters['arn_to_name'] = _arn_to_name_filter
    env.filters['icon'] = _icon_filter
    env.filters['plural'] = _plural_filter
    env.filters['sort_by'] = _sort_by_filter
    env.filters['where'] = _where_filter

    return env


# =============================================================================
# Custom Jinja2 Filters
# =============================================================================

def _format_date_filter(value: Optional[str]) -> str:
    """Format ISO timestamp to readable date.

    Args:
        value: ISO timestamp string (e.g., "2024-01-01T10:00:00")

    Returns:
        Formatted date string (e.g., "2024-01-01 10:00")
    """
    if not value:
        return "N/A"

    if 'T' in value:
        date_part = value.split('T')[0]
        time_part = value.split('T')[1].split('.')[0][:5]  # HH:MM
        return f"{date_part} {time_part}"

    return value


def _arn_to_name_filter(arn: Optional[str]) -> str:
    """Extract resource name from ARN.

    Args:
        arn: AWS ARN string (e.g., "arn:aws:ec2:us-east-1:123456789012:instance/i-12345")

    Returns:
        Resource name (e.g., "i-12345")
    """
    if not arn:
        return "N/A"

    if ':' in arn:
        return arn.split('/')[-1].split(':')[-1]

    return arn


def _icon_filter(value: Any) -> str:
    """Render boolean/State as icon.

    Args:
        value: Boolean or truthy value

    Returns:
        "✓" if truthy, "✗" otherwise
    """
    return "✓" if value else "✗"


def _plural_filter(count: int, singular: str, plural: str) -> str:
    """Return singular or plural form based on count.

    Args:
        count: Number to check
        singular: Singular form string
        plural: Plural form string

    Returns:
        singular if count == 1, plural otherwise
    """
    return singular if count == 1 else plural


def _sort_by_filter(items: List[Dict], attribute: str) -> List[Dict]:
    """Sort list of dictionaries by attribute.

    Args:
        items: List of dictionaries
        attribute: Key to sort by

    Returns:
        Sorted list
    """
    return sorted(items, key=lambda x: x.get(attribute, ''))


def _where_filter(items: List[Dict], attribute: str, value: Any) -> List[Dict]:
    """Filter list of dictionaries by attribute value.

    Args:
        items: List of dictionaries
        attribute: Key to check
        value: Value to match

    Returns:
        Filtered list
    """
    return [item for item in items if item.get(attribute) == value]


# =============================================================================
# Page Context Data Classes
# =============================================================================

@dataclass
class PageContext:
    """Global context passed to all page templates.

    Uses aws_ prefix for all AWS-specific entity variables to support
    multi-cloud future (gcp_*, azure_*).
    """
    account_name: str
    generation_time: str = field(default_factory=lambda: datetime.now().isoformat())

    # AWS-specific variables with aws_ prefix
    # Note: Types are existing model classes; only variable names use aws_ prefix
    aws_organization: Optional[Dict[str, Any]] = None  # Organization data
    aws_regions: List[Dict[str, Any]] = field(default_factory=list)  # Region data
    aws_vpcs: List[VPC] = field(default_factory=list)  # Uses existing VPC type
    aws_instances: List[EC2Instance] = field(default_factory=list)  # Uses existing EC2Instance type


# =============================================================================
# Template Rendering Functions
# =============================================================================

def render_template(
    template_name: str,
    context: Dict[str, Any],
    templates_dir: Optional[Path] = None
) -> str:
    """Render a Jinja2 template with the given context.

    Args:
        template_name: Name of template file (e.g., "pages/organizations.md.j2")
        context: Template context variables
        templates_dir: Path to templates directory (optional)

    Returns:
        Rendered template as string
    """
    env = get_template_env(templates_dir)
    template = env.get_template(template_name)

    try:
        return template.render(**context)
    except Exception as e:
        logger.error(f"Template rendering error for {template_name}: {e}")
        raise


def render_template_to_file(
    template_name: str,
    context: Dict[str, Any],
    output_path: Path,
    templates_dir: Optional[Path] = None
) -> None:
    """Render a Jinja2 template and write to file.

    Args:
        template_name: Name of template file
        context: Template context variables
        output_path: Path to write rendered output
        templates_dir: Path to templates directory (optional)
    """
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    rendered = render_template(template_name, context, templates_dir)

    with open(output_path, 'w') as f:
        f.write(rendered)

    logger.info(f"Rendered {template_name} to {output_path}")


# =============================================================================
# Context Builders for User Stories
# =============================================================================

def build_organizations_context(
    account_dir: Path,
    account_id: Optional[str] = None,
    account_name: Optional[str] = None
) -> Dict[str, Any]:
    """Build template context for organizations page.

    For multi-account organizations, uses CloudMapper organization data.
    For standalone accounts, creates a pseudo-organization with the account as master.

    Args:
        account_dir: Path to account-data directory
        account_id: AWS Account ID (optional, for standalone accounts)
        account_name: Account name (optional, for standalone accounts)

    Returns:
        Dict with aws_organization key containing AWSOrganization data
    """
    org = parse_organization_data(account_dir)

    if org:
        # Convert to dict for template rendering
        org_dict = {
            'id': org.id,
            'arn': org.arn,
            'master_account_id': org.master_account_id,
            'master_account_email': org.master_account_email,
            'accounts': [
                {
                    'id': acc.id,
                    'name': acc.name,
                    'email': acc.email,
                    'joined_method': acc.joined_method,
                    'joined_timestamp': acc.joined_timestamp,
                    'status': acc.status,
                    'is_master': acc.is_master,
                    'arn': acc.arn,
                }
                for acc in org.accounts
            ]
        }
        return {'aws_organization': org_dict}

    # No organization data found - create pseudo-organization for standalone account
    if account_id:
        logger.info(f"No organization data found, creating pseudo-organization for account {account_id}")
        org_dict = {
            'id': f'standalone-{account_id}',
            'arn': None,
            'master_account_id': account_id,
            'master_account_email': None,
            'accounts': [
                {
                    'id': account_id,
                    'name': account_name or account_id,
                    'email': None,
                    'joined_method': 'CREATED',
                    'joined_timestamp': None,
                    'status': 'ACTIVE',
                    'is_master': True,
                    'arn': None,
                }
            ]
        }
        return {'aws_organization': org_dict}

    return {'aws_organization': None}


def render_organizations_page(
    account_name: str,
    account_dir: Path,
    output_dir: Path,
    templates_dir: Optional[Path] = None,
    format_type: str = "both",
    account_id: Optional[str] = None
) -> None:
    """Render organizations.md page with embedded diagram content.

    Generates diagrams in memory and includes their content in the markdown.
    Also saves diagrams to separate files for reference.

    Args:
        account_name: Account name
        account_dir: Path to account-data directory
        output_dir: Path to output directory
        templates_dir: Path to templates directory (optional)
        format_type: Which diagram formats to generate ("plantuml", "mermaid", "both")
        account_id: AWS Account ID for standalone accounts
    """
    context = {
        'account_name': account_name,
        'generation_time': datetime.now().isoformat(),
    }
    context.update(build_organizations_context(account_dir, account_id, account_name))

    org = parse_organization_data(account_dir)
    if org:
        # Generate PlantUML diagram content
        if format_type in ('plantuml', 'both'):
            plantuml_diagram = generate_organization_plantuml(org)
            context['plantuml_diagram'] = plantuml_diagram
        else:
            context['plantuml_diagram'] = ''

        # Generate Mermaid diagram content
        if format_type in ('mermaid', 'both'):
            mermaid_diagram = generate_organization_mermaid(org)
            context['mermaid_diagram'] = mermaid_diagram
        else:
            context['mermaid_diagram'] = ''

        # Save diagrams to separate files
        diagrams_dir = Path(output_dir) / 'organizations'
        diagrams_dir.mkdir(parents=True, exist_ok=True)

        if context.get('plantuml_diagram'):
            plantuml_path = diagrams_dir / 'hierarchy.puml'
            with open(plantuml_path, 'w') as f:
                f.write(context['plantuml_diagram'])
            logger.info(f"Saved PlantUML diagram: {plantuml_path}")

        if context.get('mermaid_diagram'):
            mermaid_path = diagrams_dir / 'hierarchy.mmd'
            with open(mermaid_path, 'w') as f:
                f.write(context['mermaid_diagram'])
            logger.info(f"Saved Mermaid diagram: {mermaid_path}")
    elif account_id:
        # Create pseudo organization for standalone account and generate diagrams
        from .models import AWSOrganization, AWSAccount
        pseudo_org = AWSOrganization(
            id=f'standalone-{account_id}',
            master_account_id=account_id,
            master_account_email='',
            accounts=[
                AWSAccount(
                    id=account_id,
                    name=account_name or account_id,
                    email='',
                    status='ACTIVE',
                    is_master=True,
                    joined_method='CREATED'
                )
            ]
        )

        # Generate PlantUML diagram content
        if format_type in ('plantuml', 'both'):
            plantuml_diagram = generate_organization_plantuml(pseudo_org)
            context['plantuml_diagram'] = plantuml_diagram
        else:
            context['plantuml_diagram'] = ''

        # Generate Mermaid diagram content
        if format_type in ('mermaid', 'both'):
            mermaid_diagram = generate_organization_mermaid(pseudo_org)
            context['mermaid_diagram'] = mermaid_diagram
        else:
            context['mermaid_diagram'] = ''

        # Save diagrams to separate files
        diagrams_dir = Path(output_dir) / 'organizations'
        diagrams_dir.mkdir(parents=True, exist_ok=True)

        if context.get('plantuml_diagram'):
            plantuml_path = diagrams_dir / 'hierarchy.puml'
            with open(plantuml_path, 'w') as f:
                f.write(context['plantuml_diagram'])
            logger.info(f"Saved PlantUML diagram: {plantuml_path}")

        if context.get('mermaid_diagram'):
            mermaid_path = diagrams_dir / 'hierarchy.mmd'
            with open(mermaid_path, 'w') as f:
                f.write(context['mermaid_diagram'])
            logger.info(f"Saved Mermaid diagram: {mermaid_path}")
    else:
        context['plantuml_diagram'] = ''
        context['mermaid_diagram'] = ''

    output_path = Path(output_dir) / 'organizations.md'
    render_template_to_file('pages/organizations.md.j2', context, output_path, templates_dir)


def render_organization_diagrams(
    account_name: str,
    account_dir: Path,
    output_dir: Path,
    format_type: str = "both"
) -> None:
    """Render organization hierarchy diagrams (PlantUML and Mermaid).

    Args:
        account_name: Account name
        account_dir: Path to account-data directory
        output_dir: Path to output directory
        format_type: Which formats to generate ("plantuml", "mermaid", "both")
    """
    org = parse_organization_data(account_dir)
    if not org:
        logger.info("No organization data, skipping diagrams")
        return

    diagrams_dir = Path(output_dir) / 'organizations'
    diagrams_dir.mkdir(parents=True, exist_ok=True)

    # Generate PlantUML
    if format_type in ('plantuml', 'both'):
        plantuml_path = diagrams_dir / 'hierarchy.puml'
        plantuml_content = generate_organization_plantuml(org)
        with open(plantuml_path, 'w') as f:
            f.write(plantuml_content)
        logger.info(f"Generated PlantUML diagram: {plantuml_path}")

    # Generate Mermaid
    if format_type in ('mermaid', 'both'):
        mermaid_path = diagrams_dir / 'hierarchy.mmd'
        mermaid_content = generate_organization_mermaid(org)
        with open(mermaid_path, 'w') as f:
            f.write(mermaid_content)
        logger.info(f"Generated Mermaid diagram: {mermaid_path}")


# =============================================================================
# Network Documentation (User Story 3)
# =============================================================================

def build_networks_context(account_dir: Path, region: str = "us-east-1") -> Dict[str, Any]:
    """Build template context for networks page.

    Aggregates all resources by VPC and builds VPCContext objects.

    Args:
        account_dir: Path to account-data/{account_name} directory
        region: AWS region to load

    Returns:
        Dict with aws_vpcs key containing list of VPCContext dicts
    """
    # Load data directly using cloudmapper_loader
    # account_dir is like account-data/outlogic
    from .cloudmapper_loader import (
        load_cloudmapper_vpcs, load_cloudmapper_subnets, load_cloudmapper_security_groups,
        load_cloudmapper_instances, load_cloudmapper_ecs_clusters,
    )

    # Load all resources for this region
    vpcs = load_cloudmapper_vpcs(account_dir, region)
    subnets = load_cloudmapper_subnets(account_dir, region)
    security_groups = load_cloudmapper_security_groups(account_dir, region)
    instances = load_cloudmapper_instances(account_dir, region)
    ecs_clusters = load_cloudmapper_ecs_clusters(account_dir, region)

    # Build VPCContext objects
    vpc_contexts: Dict[str, VPCContext] = {}

    for vpc_id, vpc in vpcs.items():
        # Skip default VPCs with no custom resources
        if vpc.is_default:
            continue

        ctx = VPCContext(vpc=vpc)

        # Add subnets
        for subnet_id, subnet in subnets.items():
            if subnet.vpc_id == vpc_id:
                ctx.subnets[subnet_id] = subnet

        # Add security groups
        for sg_id, sg in security_groups.items():
            if sg.vpc_id == vpc_id:
                ctx.security_groups[sg_id] = sg

        # Add instances
        for instance_id, instance in instances.items():
            if instance.vpc_id == vpc_id:
                ctx.instances[instance_id] = instance

        # Add ECS clusters
        for cluster_name, cluster in ecs_clusters.items():
            # ECS clusters don't have vpc_id in the basic model
            # Skip for now as they'd need additional processing
            pass

        vpc_contexts[vpc_id] = ctx

    # Filter to only VPCs with custom resources
    vpcs_with_resources = [
        _vpc_context_to_dict(ctx, region)
        for ctx in vpc_contexts.values()
        if ctx.has_custom_resources
    ]

    return {'aws_vpcs': vpcs_with_resources}


def _vpc_context_to_dict(ctx: VPCContext, region: str = "us-east-1") -> Dict[str, Any]:
    """Convert VPCContext to dict for template rendering."""
    return {
        'vpc_id': ctx.vpc.vpc_id,
        'name': ctx.vpc.name,
        'cidr_block': ctx.vpc.cidr_block,
        'state': ctx.vpc.state,
        'region': region,
        'subnets': list(ctx.subnets.values()),
        'security_groups': list(ctx.security_groups.values()),
        'instances': list(ctx.instances.values()),
        'ecs_clusters': list(ctx.ecs_clusters.values()),
        'load_balancers': list(ctx.load_balancers.values()),
    }


def render_networks_page(
    account_name: str,
    account_dir: Path,
    output_dir: Path,
    templates_dir: Optional[Path] = None
) -> None:
    """Render networks.md page.

    Args:
        account_name: Account name
        account_dir: Path to account-data directory (full path including account name)
        output_dir: Path to output directory
        templates_dir: Path to templates directory (optional)
    """
    # Get all regions with data
    regions = []
    for item in account_dir.iterdir():
        if item.is_dir() and not item.name.startswith('.'):
            regions.append(item.name)

    all_vpcs = []
    for region in regions:
        context = build_networks_context(account_dir, region)
        all_vpcs.extend(context.get('aws_vpcs', []))

    full_context = {
        'account_name': account_name,
        'generation_time': datetime.now().isoformat(),
        'aws_vpcs': all_vpcs,
    }

    output_path = Path(output_dir) / 'networks.md'
    render_template_to_file('pages/networks.md.j2', full_context, output_path, templates_dir)


def render_network_diagrams(
    account_name: str,
    account_dir: Path,
    output_dir: Path,
    format_type: str = "both"
) -> None:
    """Render network diagrams for each VPC.

    Args:
        account_name: Account name
        account_dir: Path to account-data directory (full path including account name)
        output_dir: Path to output directory
        format_type: Which formats to generate ("plantuml", "mermaid", "both")
    """
    # Get all regions with data
    regions = []
    for item in account_dir.iterdir():
        if item.is_dir() and not item.name.startswith('.'):
            regions.append(item.name)

    for region in regions:
        context = build_networks_context(account_dir, region)

        for vpc_dict in context.get('aws_vpcs', []):
            vpc_id = vpc_dict['vpc_id']

            # Generate PlantUML
            if format_type in ('plantuml', 'both'):
                plantuml = generate_vpc_plantuml(vpc_dict)
                vpc_diagrams_dir = Path(output_dir) / 'networks' / vpc_id
                vpc_diagrams_dir.mkdir(parents=True, exist_ok=True)
                plantuml_path = vpc_diagrams_dir / 'diagram.puml'
                with open(plantuml_path, 'w') as f:
                    f.write(plantuml)
                logger.info(f"Generated PlantUML diagram: {plantuml_path}")

            # Generate Mermaid
            if format_type in ('mermaid', 'both'):
                mermaid = generate_vpc_mermaid(vpc_dict)
                vpc_diagrams_dir = Path(output_dir) / 'networks' / vpc_id
                vpc_diagrams_dir.mkdir(parents=True, exist_ok=True)
                mermaid_path = vpc_diagrams_dir / 'diagram.mmd'
                with open(mermaid_path, 'w') as f:
                    f.write(mermaid)
                logger.info(f"Generated Mermaid diagram: {mermaid_path}")


# =============================================================================
# INSTANCE DOCUMENTATION
# =============================================================================

def _resolve_neo4j_connection(
    account_name: str | None = None,
    neo4j_uri: str | None = None,
    neo4j_database: str | None = None,
    neo4j_username: str | None = None,
    neo4j_password: str | None = None,
):
    """Resolve Neo4j connection parameters using config.json as fallback.

    Priority: explicit params > config.json account config > config.json global defaults.

    Returns:
        Neo4jConnection or None
    """
    from .cartography_loader import connect_to_neo4j

    if neo4j_uri is not None:
        return connect_to_neo4j(
            uri=neo4j_uri,
            database=neo4j_database or "neo4j",
            username=neo4j_username or "",
            password=neo4j_password or ""
        )

    if account_name:
        from .config_loader import get_account_neo4j_config
        cfg = get_account_neo4j_config(account_name)
        return connect_to_neo4j(
            uri=cfg.uri,
            database=cfg.database,
            username=cfg.username,
            password=cfg.password
        )

    return connect_to_neo4j()


def build_instances_context(account_dir: Path, region: str = "us-east-1",
                            neo4j_uri: str | None = None,
                            neo4j_database: str | None = None,
                            neo4j_username: str | None = None,
                            neo4j_password: str | None = None) -> Dict[str, Any]:
    """Build template context for instances page with connectivity.

    Loads EC2 instances from CloudMapper and enriches with:
    - Security group details
    - Load balancer associations (from Neo4j, gracefully degrades)
    - Additional instance attributes (if needed via boto3)

    Args:
        account_dir: Path to account-data/{account}/ directory
        region: AWS region to load instances from
        neo4j_uri: Neo4j connection URI (optional, uses config.json if None)
        neo4j_database: Neo4j database name (optional, uses config.json if None)
        neo4j_username: Neo4j username (optional, uses config.json if None)
        neo4j_password: Neo4j password (optional, uses config.json if None)

    Returns:
        Context dict with aws_instances list of enriched instance data
    """
    from .cloudmapper_loader import load_cloudmapper_instances, load_cloudmapper_security_groups
    from .cartography_loader import load_cartography_load_balancers

    instances_dict = load_cloudmapper_instances(account_dir, region)
    sg_lookup = load_cloudmapper_security_groups(account_dir, region)

    account_name = account_dir.name
    neo4j_conn = _resolve_neo4j_connection(
        account_name=account_name,
        neo4j_uri=neo4j_uri,
        neo4j_database=neo4j_database,
        neo4j_username=neo4j_username,
        neo4j_password=neo4j_password,
    )

    # Enrich instances with connectivity info
    enriched_instances = []
    for instance in instances_dict.values():
        instance_dict = asdict(instance)

        # Add security group details
        sg_details = []
        for sg_id in instance.security_groups:
            if sg_id in sg_lookup:
                sg = sg_lookup[sg_id]
                sg_details.append({
                    'group_id': sg.group_id,
                    'group_name': sg.group_name,
                    'description': sg.description
                })
        instance_dict['security_groups_details'] = sg_details

        # Query load balancers from Neo4j (if available)
        load_balancers = []
        if neo4j_conn:
            load_balancers = load_cartography_load_balancers(neo4j_conn, instance.instance_id)
        instance_dict['load_balancers'] = [asdict(lb) for lb in load_balancers]

        # IAM role is already in the model
        instance_dict['iam_role'] = instance.iam_role

        # Add monitoring state (from CloudMapper data)
        instance_dict['monitoring'] = getattr(instance, 'monitoring', False)

        enriched_instances.append(instance_dict)

    # Close Neo4j connection if we made one
    if neo4j_conn:
        neo4j_conn.close()

    return {
        'aws_instances': enriched_instances,
        'generation_time': datetime.now(timezone.utc).isoformat(),
    }


def render_instances_page(account_dir: Path, output_dir: Path,
                          account_name: str, region: str = "us-east-1",
                          neo4j_uri: str | None = None,
                          neo4j_database: str | None = None,
                          neo4j_username: str | None = None,
                          neo4j_password: str | None = None) -> None:
    """Render instances.md page with detailed instance information.

    Args:
        account_dir: Path to account-data/{account}/ directory
        output_dir: Base output directory for generated docs
        account_name: AWS account name
        region: AWS region
        neo4j_uri: Neo4j connection URI (optional, uses config.json if None)
        neo4j_database: Neo4j database name (optional, uses config.json if None)
        neo4j_username: Neo4j username (optional, uses config.json if None)
        neo4j_password: Neo4j password (optional, uses config.json if None)
    """
    context = build_instances_context(account_dir, region, neo4j_uri, neo4j_database, neo4j_username, neo4j_password)
    context['account_name'] = account_name

    render_template_to_file('pages/instances.md.j2', context, output_dir / 'instances.md')


def render_instance_diagrams(account_dir: Path, output_dir: Path,
                             region: str = "us-east-1",
                             diagram_format: str = "both",
                             neo4j_uri: str | None = None,
                             neo4j_database: str | None = None,
                             neo4j_username: str | None = None,
                             neo4j_password: str | None = None) -> None:
    """Render instance connectivity diagrams (PlantUML and Mermaid).

    Generates per-instance diagrams showing:
    - VPC and subnet placement
    - Security group attachments
    - Instance profile and IAM role
    - Tags
    - Key pair

    Args:
        account_dir: Path to account-data/{account}/ directory
        output_dir: Base output directory for generated docs
        region: AWS region
        diagram_format: Which diagram formats to generate ('plantuml', 'mermaid', 'both')
        neo4j_uri: Neo4j connection URI (optional, uses config.json if None)
        neo4j_database: Neo4j database name (optional, uses config.json if None)
        neo4j_username: Neo4j username (optional, uses config.json if None)
        neo4j_password: Neo4j password (optional, uses config.json if None)
    """
    from .cloudmapper_loader import (
        load_cloudmapper_instances, load_cloudmapper_vpcs,
        load_cloudmapper_subnets, load_cloudmapper_security_groups
    )
    from .cartography_loader import load_cartography_instance_details

    instances_dict = load_cloudmapper_instances(account_dir, region)
    vpcs_dict = load_cloudmapper_vpcs(account_dir, region)
    subnets_dict = load_cloudmapper_subnets(account_dir, region)
    security_groups_dict = load_cloudmapper_security_groups(account_dir, region)

    account_name = account_dir.name
    neo4j_conn = _resolve_neo4j_connection(
        account_name=account_name,
        neo4j_uri=neo4j_uri,
        neo4j_database=neo4j_database,
        neo4j_username=neo4j_username,
        neo4j_password=neo4j_password,
    )

    for instance in instances_dict.values():
        instance_dir = output_dir / 'instances' / instance.instance_id
        instance_dir.mkdir(parents=True, exist_ok=True)

        # Gather related resources
        vpc = vpcs_dict.get(instance.vpc_id)
        subnet = subnets_dict.get(instance.subnet_id) if instance.subnet_id else None
        instance_sgs = [security_groups_dict.get(sg_id) for sg_id in instance.security_groups if sg_id in security_groups_dict]
        instance_sgs = [sg for sg in instance_sgs if sg is not None]

        # Load Neo4j details if connection available
        neo4j_details = {}
        if neo4j_conn:
            neo4j_details = load_cartography_instance_details(neo4j_conn, instance.instance_id)

        # Build instance dict for diagram generation
        instance_dict = {
            'instance': instance,
            'vpc': vpc,
            'subnet': subnet,
            'security_groups': instance_sgs,
            'neo4j_details': neo4j_details,
        }

        if diagram_format in ('plantuml', 'both'):
            plantuml = generate_instance_plantuml(instance_dict)
            (instance_dir / 'diagram.puml').write_text(plantuml)

        if diagram_format in ('mermaid', 'both'):
            mermaid = generate_instance_mermaid(instance_dict)
            (instance_dir / 'diagram.mmd').write_text(mermaid)

    # Close Neo4j connection if we made one
    if neo4j_conn:
        neo4j_conn.close()


# =============================================================================
# VPC OVERVIEW DOCUMENTATION
# =============================================================================

def build_vpc_overview_context(
    account_dir: Path,
    account_name: str,
    account_id: str | None = None,
    neo4j_uri: str | None = None,
    neo4j_database: str | None = None,
    neo4j_username: str | None = None,
    neo4j_password: str | None = None,
) -> Dict[str, Any]:
    """Build template context for VPC overview pages.

    Loads VPCs with at least one EC2 instance from all regions,
    enriched with Neo4j data.

    Args:
        account_dir: Path to account-data/{account}/ directory
        account_name: AWS account name
        account_id: AWS Account ID for filtering (e.g., "914269750698")
        neo4j_uri: Neo4j connection URI (optional, uses config.json if None)
        neo4j_database: Neo4j database name (optional, uses config.json if None)
        neo4j_username: Neo4j username (optional, uses config.json if None)
        neo4j_password: Neo4j password (optional, uses config.json if None)

    Returns:
        Context dict with vpcs_overview list of VPC overview data
    """
    from .cloudmapper_loader import load_cloudmapper_vpcs
    from .cartography_loader import load_cartography_vpc_overview_data

    # Get all regions with data
    regions = []
    for item in account_dir.iterdir():
        if item.is_dir() and not item.name.startswith('.'):
            regions.append(item.name)

    neo4j_conn = _resolve_neo4j_connection(
        account_name=account_name,
        neo4j_uri=neo4j_uri,
        neo4j_database=neo4j_database,
        neo4j_username=neo4j_username,
        neo4j_password=neo4j_password,
    )

    if neo4j_conn and account_id:
        # Load VPC overview data from Neo4j, filtered by account
        all_vpcs_data = load_cartography_vpc_overview_data(neo4j_conn, account_id)
        neo4j_conn.close()

        return {
            'vpcs_overview': list(all_vpcs_data.values()),
            'neo4j_connected': True,
        }
    else:
        # Fallback: load from CloudMapper (limited data)
        all_vpcs_data = {}
        for region in regions:
            vpcs_dict = load_cloudmapper_vpcs(account_dir, region)
            for vpc_id, vpc in vpcs_dict.items():
                if vpc_id not in all_vpcs_data:
                    all_vpcs_data[vpc_id] = {
                        'vpc_id': vpc_id,
                        'vpc_name': vpc.name or vpc_id,
                        'vpc_cidr': vpc.cidr_block or '',
                        'region': region,
                        'is_default': vpc.is_default,
                        'subnets': {},
                        'internet_gateways': [],
                        'nat_gateways': [],
                        'eks_clusters': [],
                        'ecs_clusters': [],
                    }

        return {
            'vpcs_overview': list(all_vpcs_data.values()),
            'neo4j_connected': False,
        }


def render_vpc_overview_pages(
    account_dir: Path,
    output_dir: Path,
    account_name: str,
    account_id: str | None = None,
    diagram_format: str = "both",
    neo4j_uri: str | None = None,
    neo4j_database: str | None = None,
    neo4j_username: str | None = None,
    neo4j_password: str | None = None,
) -> None:
    """Render VPC overview pages and diagrams.

    Generates one page per VPC with comprehensive resource overview.

    Args:
        account_dir: Path to account-data/{account}/ directory
        output_dir: Base output directory for generated docs
        account_name: AWS account name
        account_id: AWS Account ID for filtering (e.g., "914269750698")
        diagram_format: Which diagram formats to generate ('plantuml', 'mermaid', 'both')
        neo4j_uri: Neo4j connection URI (optional, uses config.json if None)
        neo4j_database: Neo4j database name (optional, uses config.json if None)
        neo4j_username: Neo4j username (optional, uses config.json if None)
        neo4j_password: Neo4j password (optional, uses config.json if None)
    """
    context = build_vpc_overview_context(
        account_dir, account_name, account_id,
        neo4j_uri, neo4j_database, neo4j_username, neo4j_password
    )
    vpcs_data = context.get('vpcs_overview', [])
    neo4j_connected = context.get('neo4j_connected', False)

    for vpc_data in vpcs_data:
        vpc_id = vpc_data['vpc_id']
        vpc_name = vpc_data.get('vpc_name', vpc_id)
        region = vpc_data.get('region', '')

        # Create VPC output directory: output_dir/region/vpc_overview/vpc_id
        # Note: output_dir already includes account_name from generate_docs.py
        vpc_dir = output_dir / region / 'vpc_overview' / vpc_id
        vpc_dir.mkdir(parents=True, exist_ok=True)

        # Pre-calculate resource counts
        subnets_data = vpc_data.get('subnets', {})
        db_subnet_groups = vpc_data.get('db_subnet_groups', [])
        total_instances = sum(len(s.get('instances', [])) for s in subnets_data.values())
        total_rds = sum(len(dsg.get('rds_instances', [])) for dsg in db_subnet_groups)
        total_lb = sum(len(s.get('load_balancers', [])) for s in subnets_data.values())

        # Generate diagrams FIRST to embed content in markdown
        plantuml_content = ""
        mermaid_content = ""

        # Generate PlantUML diagram
        if diagram_format in ('plantuml', 'both'):
            plantuml_content = generate_vpc_overview_plantuml(vpc_data)
            plantuml_path = vpc_dir / f'vpc_overview_{vpc_id}.puml'
            with open(plantuml_path, 'w') as f:
                f.write(plantuml_content)
            logger.info(f"Generated PlantUML diagram: {plantuml_path}")

        # Generate Mermaid diagram
        if diagram_format in ('mermaid', 'both'):
            mermaid_content = generate_vpc_overview_mermaid(vpc_data)
            mermaid_path = vpc_dir / f'vpc_overview_{vpc_id}.mmd'
            with open(mermaid_path, 'w') as f:
                f.write(mermaid_content)
            logger.info(f"Generated Mermaid diagram: {mermaid_path}")

        # Render markdown page with embedded diagram content
        page_context = {
            'account_name': account_name,
            'vpc_id': vpc_id,
            'vpc_name': vpc_name,
            'vpc_cidr': vpc_data.get('vpc_cidr', ''),
            'region': vpc_data.get('region', ''),
            'is_default': vpc_data.get('is_default', False),
            'subnets': vpc_data.get('subnets', {}),
            'db_subnet_groups': db_subnet_groups,
            'internet_gateways': vpc_data.get('internet_gateways', []),
            'nat_gateways': vpc_data.get('nat_gateways', []),
            'eks_clusters': vpc_data.get('eks_clusters', []),
            'ecs_clusters': vpc_data.get('ecs_clusters', []),
            'total_instances': total_instances,
            'total_rds': total_rds,
            'total_lb': total_lb,
            'plantuml_content': plantuml_content,
            'mermaid_content': mermaid_content,
            'generation_time': __import__('datetime').datetime.now().isoformat(),
        }

        render_template_to_file(
            'pages/vpc_overview.md.j2',
            page_context,
            vpc_dir / f'{vpc_id}.md'
        )


# =============================================================================
# REGION DOCUMENTATION (User Story 2)
# =============================================================================

def build_regions_context(account_dir: Path) -> Dict[str, Any]:
    """Build template context for regions page.

    Scans all regions and detects those with custom-created resources,
    building AWSRegion objects with custom resource counts.

    Args:
        account_dir: Path to account-data/{account}/ directory

    Returns:
        Context dict with aws_regions list of regions with custom resources
    """
    from .cloudmapper_loader import (
        load_cloudmapper_vpcs, load_cloudmapper_subnets,
        load_cloudmapper_security_groups, load_cloudmapper_instances,
    )

    # Get all region directories
    regions = []
    for item in account_dir.iterdir():
        if item.is_dir() and not item.name.startswith('.'):
            regions.append(item.name)

    regions_with_custom_resources = []

    for region in sorted(regions):
        # Load resources for this region
        vpcs_dict = load_cloudmapper_vpcs(account_dir, region)
        subnets_dict = load_cloudmapper_subnets(account_dir, region)
        security_groups_dict = load_cloudmapper_security_groups(account_dir, region)
        instances_dict = load_cloudmapper_instances(account_dir, region)

        # Count custom resources (non-default)
        # VPCs: custom if is_default is False
        custom_vpcs = sum(1 for vpc in vpcs_dict.values() if not vpc.is_default)

        # Security groups: custom if name doesn't start with 'default'
        custom_sgs = sum(1 for sg in security_groups_dict.values()
                         if not sg.group_name.startswith('default'))

        # Instances and subnets: all are custom-created
        custom_instances = len(instances_dict)
        custom_subnets = len(subnets_dict)

        # Only include regions with at least one custom resource
        if custom_vpcs + custom_sgs + custom_instances + custom_subnets > 0:
            custom_resources = {
                'vpcs': custom_vpcs,
                'subnets': custom_subnets,
                'security_groups': custom_sgs,
                'instances': custom_instances,
            }

            # Remove zero-count resources
            custom_resources = {k: v for k, v in custom_resources.items() if v > 0}

            region_obj = {
                'name': region,
                'custom_resources': custom_resources,
            }
            regions_with_custom_resources.append(region_obj)

    return {
        'aws_regions': regions_with_custom_resources,
        'generation_time': datetime.now(timezone.utc).isoformat(),
    }


def render_regions_page(account_dir: Path, output_dir: Path,
                        account_name: str) -> None:
    """Render regions.md page with region summaries.

    Args:
        account_dir: Path to account-data/{account}/ directory
        output_dir: Base output directory for generated docs
        account_name: AWS account name
    """
    context = build_regions_context(account_dir)
    context['account_name'] = account_name

    render_template_to_file('pages/regions.md.j2', context, output_dir / 'regions.md')


# =============================================================================
# DIAGRAM VALIDATION
# =============================================================================

@dataclass
class ValidationResult:
    """Result of a heuristic diagram-syntax check."""
    ok: bool
    reasons: List[str] = field(default_factory=list)


def validate_plantuml_syntax(plantuml_content: str) -> ValidationResult:
    """Heuristically validate PlantUML deployment-diagram syntax.

    Checks: non-empty; exactly one ``@startuml`` before one ``@enduml``; and
    globally balanced ``{}`` across the diagram body.

    Args:
        plantuml_content: PlantUML diagram source

    Returns:
        ValidationResult with ``ok`` and, on failure, human-readable ``reasons``.
    """
    if not plantuml_content:
        return ValidationResult(False, ["empty content"])

    text = plantuml_content.strip()
    start_idx = text.lower().find("@startuml")
    end_idx = text.lower().find("@enduml")
    if start_idx == -1 or end_idx == -1 or start_idx > end_idx:
        return ValidationResult(False, ["missing or misordered @startuml/@enduml"])

    body = text[start_idx:end_idx]
    opens, closes = body.count("{"), body.count("}")
    if opens != closes:
        return ValidationResult(False, [f"unbalanced braces: {opens} open / {closes} close"])

    return ValidationResult(True)


def validate_mermaid_syntax(mermaid_content: str) -> ValidationResult:
    """Heuristically validate Mermaid flowchart syntax.

    Checks: non-empty; a ``flowchart|graph <dir>`` declaration on the first
    non-comment line; and balanced ``subgraph``/``end``.

    Args:
        mermaid_content: Mermaid diagram source

    Returns:
        ValidationResult with ``ok`` and, on failure, human-readable ``reasons``.
    """
    if not mermaid_content:
        return ValidationResult(False, ["empty content"])

    lines = [ln.strip() for ln in mermaid_content.strip().split("\n")]
    decl_re = re.compile(r"^(flowchart|graph)\s+(TB|TD|BT|RL|LR)\b")
    code_lines = [ln for ln in lines if ln and not ln.startswith("%%")]
    if not code_lines or not decl_re.match(code_lines[0]):
        return ValidationResult(False, ["missing 'flowchart/graph <dir>' declaration"])

    subgraph_count = sum(1 for ln in lines if ln.startswith("subgraph "))
    end_count = sum(1 for ln in lines if ln == "end")
    if subgraph_count != end_count:
        return ValidationResult(
            False,
            [f"unbalanced subgraph/end: {subgraph_count} subgraph / {end_count} end"],
        )

    return ValidationResult(True)


def _validate_and_write_diagram(
    content: str,
    path: Path,
    label: str,
    validator,
) -> bool:
    """Validate a diagram then write it; skip + warn on validation failure (FR-011).

    Args:
        content: diagram source text
        path: output file path
        label: human label for logging (e.g. "PlantUML")
        validator: callable(str) -> ValidationResult

    Returns:
        True if the file was written; False if it was skipped as invalid.
    """
    result = validator(content)
    if not result.ok:
        logger.warning(
            f"Skipping invalid {label} diagram {path}: {', '.join(result.reasons)}"
        )
        return False
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(content)
    logger.info(f"Generated {label} diagram: {out}")
    return True


# =============================================================================
# RESOURCE OVERVIEW DOCUMENTATION
# =============================================================================

def build_resource_overview_context(
    account_dir: Path,
    account_name: str,
    account_id: str | None = None,
    neo4j_uri: str | None = None,
    neo4j_database: str | None = None,
    neo4j_username: str | None = None,
    neo4j_password: str | None = None,
) -> Dict[str, Any]:
    """Build template context for resource overview pages.

    Loads all resources from all regions via Neo4j/Cartography.
    Organizes resources by region for a unified markdown table view.

    Args:
        account_dir: Path to account-data/{account}/ directory
        account_name: AWS account name
        account_id: AWS Account ID for filtering (e.g., "914269750698")
        neo4j_uri: Neo4j connection URI (optional, uses config.json if None)
        neo4j_database: Neo4j database name (optional, uses config.json if None)
        neo4j_username: Neo4j username (optional, uses config.json if None)
        neo4j_password: Neo4j password (optional, uses config.json if None)

    Returns:
        Context dict with:
        - regions: list of regions with resources
        - resources_by_region: dict mapping region to RegionResources dataclass
        - neo4j_connected: bool
    """
    from .neo4j_queries import build_resource_overview

    conn = _resolve_neo4j_connection(
        account_name=account_name,
        neo4j_uri=neo4j_uri,
        neo4j_database=neo4j_database,
        neo4j_username=neo4j_username,
        neo4j_password=neo4j_password,
    )

    if not conn or not conn.connected:
        logger.warning("Neo4j connection failed, resource overview requires Neo4j")
        return {
            'regions': [],
            'resources_by_region': {},
            'neo4j_connected': False,
        }

    if not account_id:
        logger.warning("Account ID is required for resource overview")
        return {
            'regions': [],
            'resources_by_region': {},
            'neo4j_connected': False,
        }

    try:
        overview = build_resource_overview(conn, account_id)

        # Convert RegionResources list to dict for template access
        resources_by_region = {
            region.region: region
            for region in overview.regions
            if region.total_resources > 0
        }

        # Filter out regions with no resources
        regions_with_resources = [
            region.region
            for region in overview.regions
            if region.total_resources > 0
        ]

        return {
            'regions': sorted(regions_with_resources),
            'resources_by_region': resources_by_region,
            'neo4j_connected': overview.neo4j_connected,
        }
    finally:
        conn.close()


def compute_resource_overview(
    account_dir: Path,
    output_dir: Path,
    account_name: str,
    account_id: str | None = None,
    neo4j_uri: str | None = None,
    neo4j_database: str | None = None,
    neo4j_username: str | None = None,
    neo4j_password: str | None = None,
) -> None:
    """Render resource overview page with unified markdown table.

    Generates a single page with all resources organized by region.

    Args:
        account_dir: Path to account-data/{account}/ directory
        output_dir: Base output directory for generated docs
        account_name: AWS account name
        account_id: AWS Account ID for filtering (e.g., "914269750698")
        neo4j_uri: Neo4j connection URI (optional, uses config.json if None)
        neo4j_database: Neo4j database name (optional, uses config.json if None)
        neo4j_username: Neo4j username (optional, uses config.json if None)
        neo4j_password: Neo4j password (optional, uses config.json if None)
    """
    context = build_resource_overview_context(
        account_dir, account_name, account_id,
        neo4j_uri, neo4j_database, neo4j_username, neo4j_password
    )

    if not context.get('neo4j_connected'):
        logger.warning("Skipping resource overview: Neo4j not connected")
        return

    page_context = {
        'account_name': account_name,
        'regions': context.get('regions', []),
        'resources_by_region': context.get('resources_by_region', {}),
        'generation_time': datetime.now().isoformat(),
    }

    # Create output directory if needed
    output_dir.mkdir(parents=True, exist_ok=True)

    render_template_to_file(
        'pages/resource_overview.md.j2',
        page_context,
        output_dir / 'resource_overview.md'
    )

    logger.info(f"Resource overview generated: {output_dir / 'resource_overview.md'}")


# =============================================================================
# ECS CLUSTER DOCUMENTATION
# =============================================================================

def build_ecs_cluster_context(
    account_dir: Path,
    cluster_name: str,
    region: str = "us-east-1",
    neo4j_uri: str | None = None,
    neo4j_database: str | None = None,
    neo4j_username: str | None = None,
    neo4j_password: str | None = None,
) -> Dict[str, Any]:
    """Build template context for ECS cluster page with enhanced data.

    Loads basic cluster data from CloudMapper and enriches with
    services, containers, and load balancers from Neo4j.

    Args:
        account_dir: Path to account-data/{account}/ directory
        cluster_name: Name of ECS cluster
        region: AWS region
        neo4j_uri: Neo4j connection URI (optional, uses config.json if None)
        neo4j_database: Neo4j database name (optional, uses config.json if None)
        neo4j_username: Neo4j username (optional, uses config.json if None)
        neo4j_password: Neo4j password (optional, uses config.json if None)

    Returns:
        Context dict with cluster data including enhanced Neo4j information
    """
    from .cloudmapper_loader import load_cloudmapper_ecs_clusters
    from .cartography_loader import load_cartography_ecs_cluster_enhanced

    clusters_dict = load_cloudmapper_ecs_clusters(account_dir, region)
    cluster = clusters_dict.get(cluster_name)

    if not cluster:
        logger.warning(f"ECS cluster {cluster_name} not found in CloudMapper data")
        return {
            'cluster': None,
            'enhanced_cluster': None,
            'neo4j_connected': False,
        }

    account_name = account_dir.name
    neo4j_conn = _resolve_neo4j_connection(
        account_name=account_name,
        neo4j_uri=neo4j_uri,
        neo4j_database=neo4j_database,
        neo4j_username=neo4j_username,
        neo4j_password=neo4j_password,
    )
    enhanced_cluster = None
    neo4j_connected = False

    if neo4j_conn:
        try:
            enhanced_cluster = load_cartography_ecs_cluster_enhanced(neo4j_conn, cluster_name)
            neo4j_connected = True
        finally:
            neo4j_conn.close()

    return {
        'cluster': cluster,
        'enhanced_cluster': enhanced_cluster,
        'neo4j_connected': neo4j_connected,
        'region': region,
    }


def render_ecs_cluster_pages(
    account_dir: Path,
    output_dir: Path,
    account_name: str,
    cluster_name: str,
    region: str = "us-east-1",
    diagram_format: str = "both",
    neo4j_uri: str | None = None,
    neo4j_database: str | None = None,
    neo4j_username: str | None = None,
    neo4j_password: str | None = None,
) -> None:
    """Render ECS cluster page with enhanced documentation using Jinja2 templates.

    Generates comprehensive ECS cluster documentation including:
    - Basic cluster attributes
    - ECS services with task counts and launch types
    - ECS containers with service associations
    - Load balancers exposing containers
    - Service to load balancer mappings
    - PlantUML and Mermaid diagrams

    Args:
        account_dir: Path to account-data/{account}/ directory
        output_dir: Base output directory for generated docs
        account_name: AWS account name
        cluster_name: Name of ECS cluster
        region: AWS region
        diagram_format: Which diagram formats to generate ('plantuml', 'mermaid', 'both')
        neo4j_uri: Neo4j connection URI (optional, uses config.json if None)
        neo4j_database: Neo4j database name (optional, uses config.json if None)
        neo4j_username: Neo4j username (optional, uses config.json if None)
        neo4j_password: Neo4j password (optional, uses config.json if None)
    """
    from .diagrams import generate_ecs_cluster_plantuml, generate_ecs_cluster_mermaid

    context = build_ecs_cluster_context(
        account_dir, cluster_name, region,
        neo4j_uri, neo4j_database, neo4j_username, neo4j_password
    )

    cluster = context.get('cluster')
    enhanced_cluster = context.get('enhanced_cluster')
    neo4j_connected = context.get('neo4j_connected', False)

    if not cluster:
        logger.warning(f"Skipping ECS cluster {cluster_name}: not found")
        return

    # Create cluster output directory: output_dir/region/ecs/cluster_name
    cluster_dir = output_dir / region / 'ecs' / cluster_name
    cluster_dir.mkdir(parents=True, exist_ok=True)

    # Prepare cluster data for diagram generation
    cluster_data = {
        'cluster': cluster,
        'services': enhanced_cluster.services if enhanced_cluster else {},
        'containers': enhanced_cluster.containers if enhanced_cluster else {},
        'load_balancers': enhanced_cluster.load_balancers if enhanced_cluster else {},
    }

    # Generate PlantUML diagram
    if diagram_format in ('plantuml', 'both'):
        plantuml_content = generate_ecs_cluster_plantuml(cluster_data)
        plantuml_path = cluster_dir / f'ecs_{cluster_name}.puml'
        with open(plantuml_path, 'w') as f:
            f.write(plantuml_content)
        logger.info(f"Generated PlantUML diagram: {plantuml_path}")
    else:
        plantuml_content = ''

    # Generate Mermaid diagram
    if diagram_format in ('mermaid', 'both'):
        mermaid_content = generate_ecs_cluster_mermaid(cluster_data)
        mermaid_path = cluster_dir / f'ecs_{cluster_name}.mmd'
        with open(mermaid_path, 'w') as f:
            f.write(mermaid_content)
        logger.info(f"Generated Mermaid diagram: {mermaid_path}")
    else:
        mermaid_content = ''

    # Prepare template context with diagram content
    from .models import AccountData
    account_data = AccountData(
        account_name=account_name,
        account_id='',  # Not needed for this function
        ecs_clusters={cluster_name: cluster}
    )

    page_context = {
        'account_name': account_name,
        'account_data': account_data,
        'cluster_name': cluster_name,
        'cluster': cluster,
        'enhanced_cluster_data': enhanced_cluster,
        'neo4j_connected': neo4j_connected,
        'plantuml_content': plantuml_content,
        'mermaid_content': mermaid_content,
        'region': region,
        'generation_time': datetime.now().isoformat(),
    }

    # Render markdown page using Jinja2 template
    render_template_to_file(
        'pages/ecs_cluster.md.j2',
        page_context,
        cluster_dir / f'ecs_{cluster_name}.md'
    )

    logger.info(f"Generated ECS cluster documentation: {cluster_dir / f'ecs_{cluster_name}.md'}")


# =============================================================================
# HIGH-LEVEL 4+1 DOCUMENTATION (highlevel_4p1 renderer)
# =============================================================================

def build_highlevel_4p1_context(
    env: str,
    project: str,
    account_name: str,
    account_dir: Path,
    region: str | None = None,
    neo4j_uri: str | None = None,
    neo4j_database: str | None = None,
    neo4j_username: str | None = None,
    neo4j_password: str | None = None,
) -> EnvironmentOverview:
    """Build the EnvironmentOverview for one env from the Cartography graph.

    Resolves the Neo4j connection via config.json, loads the high-level view,
    then best-effort enriches missing EC2 names from CloudMapper account-data
    (FR-015). Never raises on a missing connection (returns an empty overview).
    """
    from .cartography_loader import load_highlevel_view

    conn = _resolve_neo4j_connection(
        account_name, neo4j_uri, neo4j_database, neo4j_username, neo4j_password,
    )
    try:
        overview = load_highlevel_view(conn, env, project, region)
    finally:
        if conn:
            conn.close()

    _enrich_ec2_names_from_account_data(overview, account_dir, overview.region)
    return overview


def _enrich_ec2_names_from_account_data(
    overview: EnvironmentOverview, account_dir: Path, region: str,
) -> None:
    """FR-015: fill missing EC2 Name tags from CloudMapper account-data (best-effort)."""
    if not region or not Path(account_dir).exists():
        return
    try:
        from .cloudmapper_loader import load_cloudmapper_instances
        cm = load_cloudmapper_instances(Path(account_dir), region)
    except Exception as e:  # noqa: BLE001 - best-effort enrichment
        logger.debug(f"CloudMapper name enrichment skipped: {e}")
        return
    name_by_id = {
        iid: (inst.tags.get("Name") or "")
        for iid, inst in cm.items() if inst.tags.get("Name")
    }
    if not name_by_id:
        return
    for ec2 in _iter_all_ec2(overview):
        if not ec2.tags.get("Name") and ec2.instance_id in name_by_id:
            ec2.tags["Name"] = name_by_id[ec2.instance_id]


def _iter_all_ec2(overview: EnvironmentOverview):
    """Yield every EC2 instance in the overview (ASG members + standalone)."""
    for asg in overview.autoscaling_groups:
        yield from asg.members
    yield from overview.standalone_instances


def render_highlevel_4p1_pages(
    env: str,
    project: str,
    account_name: str,
    account_dir: Path,
    output_dir: Path,
    diagram_format: str = "both",
    neo4j_uri: str | None = None,
    neo4j_database: str | None = None,
    neo4j_username: str | None = None,
    neo4j_password: str | None = None,
    run_summary: list | None = None,
    overview: EnvironmentOverview | None = None,
) -> dict:
    """Render one high-level 4+1 document set for an environment (US1).

    Generates PlantUML + Mermaid, validates each before writing (FR-011,
    skip-invalid + report), renders the markdown page, and appends a per-env
    summary to ``run_summary`` (FR-018). Empty environments get a notice (FR-016).
    Pass ``overview`` to bypass the graph (used by tests / sparse-env paths).
    """
    from .diagrams.highlevel_4p1 import (
        generate_highlevel_mermaid,
        generate_highlevel_plantuml,
    )

    if overview is None:
        overview = build_highlevel_4p1_context(
            env, project, account_name, account_dir, None,
            neo4j_uri, neo4j_database, neo4j_username, neo4j_password,
        )
    hl_dir = Path(output_dir) / "highlevel_4p1"
    base = f"{env}-{project}-architecture"
    summary = _new_run_summary(env, project, overview)

    if overview.is_empty:
        overview.notes.append("No high-level resources found for this Environment+Project.")
        _render_highlevel_page(overview, account_name, hl_dir, base, "", "")
        summary["notes"] = list(overview.notes)
        _append_summary(run_summary, summary)
        return summary

    puml = generate_highlevel_plantuml(overview)
    mmd = generate_highlevel_mermaid(overview)
    if diagram_format in ("plantuml", "both"):
        if _validate_and_write_diagram(puml, hl_dir / f"{base}.puml", "PlantUML", validate_plantuml_syntax):
            summary["rendered"].append("plantuml")
        else:
            summary["invalid"].append("plantuml")
    if diagram_format in ("mermaid", "both"):
        if _validate_and_write_diagram(mmd, hl_dir / f"{base}.mmd", "Mermaid", validate_mermaid_syntax):
            summary["rendered"].append("mermaid")
        else:
            summary["invalid"].append("mermaid")
    _render_highlevel_page(overview, account_name, hl_dir, base, puml, mmd)
    _append_summary(run_summary, summary)
    return summary


def _new_run_summary(env: str, project: str, overview: EnvironmentOverview) -> dict:
    """Initialize a per-environment run-summary entry (FR-018)."""
    return {
        "environment": env,
        "project": project,
        "found": dict(overview.found_counts),
        "rendered": [],
        "invalid": [],
        "notes": list(overview.notes),
    }


def _append_summary(run_summary: list | None, summary: dict) -> None:
    """Append a summary entry to the shared run-summary list, if provided."""
    if run_summary is not None:
        run_summary.append(summary)


def _render_highlevel_page(
    overview: EnvironmentOverview,
    account_name: str,
    hl_dir: Path,
    base: str,
    plantuml_content: str,
    mermaid_content: str,
) -> None:
    """Render the markdown page embedding both diagrams + textual summary."""
    context = {
        "account_name": account_name,
        "environment": overview.environment,
        "project": overview.project,
        "region": overview.region,
        "vpc": overview.vpc,
        "internet_gateways": overview.internet_gateways,
        "load_balancers": overview.load_balancers,
        "autoscaling_groups": overview.autoscaling_groups,
        "standalone_instances": overview.standalone_instances,
        "databases": overview.databases,
        "found_counts": overview.found_counts,
        "notes": overview.notes,
        "plantuml_content": plantuml_content,
        "mermaid_content": mermaid_content,
        "generation_time": datetime.now().isoformat(),
    }
    render_template_to_file("pages/highlevel_4p1.md.j2", context, hl_dir / f"{base}.md")
