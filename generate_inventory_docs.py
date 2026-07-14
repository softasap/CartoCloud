#!/usr/bin/env python3
"""
generate_inventory_docs.py

AWS Inventory Documentation Generator

Generates PlantUML and Mermaid diagrams with companion markdown documentation
from CloudMapper and Cartography data. Focuses on EC2 instances, ECS/EKS clusters
within their VPC, subnet, and security group network context.
"""

import argparse
import logging
import os
import sys
from pathlib import Path

from inventory_shared.loader import load_account_data
from inventory_shared.diagram_generators import (
    generate_instance_plantuml, generate_instance_mermaid,
    generate_ecs_plantuml, generate_ecs_mermaid
)
from inventory_shared.markdown_writer import (
    write_instance_documentation, write_ecs_documentation
)
from inventory_shared.template_context import (
    render_vpc_overview_pages, compute_resource_overview,
    render_organizations_page
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Generate AWS inventory documentation with diagrams",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate all diagrams for demo account
  python generate_inventory_docs.py --account demo

  # Generate only EC2 instance diagrams
  python generate_inventory_docs.py --account demo --type instances

  # Generate ECS diagrams without Neo4j
  python generate_inventory_docs.py --account demo --type ecs --no-neo4j

  # Generate EKS diagrams with custom Neo4j URI
  python generate_inventory_docs.py --account demo --type eks --neo4j-uri bolt://localhost:7687

  # Generate only PlantUML diagrams
  python generate_inventory_docs.py --account demo --format plantuml
        """
    )

    parser.add_argument(
        '--account',
        required=True,
        help='Account name in account-data/ directory'
    )

    parser.add_argument(
        '--account-dir',
        default='account-data',
        help='Base directory for account data (default: account-data)'
    )

    parser.add_argument(
        '--type',
        choices=['instances', 'ecs', 'vpc_overview', 'resource_overview', 'highlevel_4p1', 'all'],
        default='all',
        help='Resource type to generate diagrams for (default: all)'
    )

    parser.add_argument(
        '--region',
        default='all',
        help='AWS region to process (default: all). Use "all" to process all regions with data.'
    )

    parser.add_argument(
        '--output-dir',
        default='inventory_documentation',
        help='Output directory for generated documentation (default: inventory_documentation)'
    )

    parser.add_argument(
        '--neo4j-uri',
        default=os.getenv('NEO4J_URI'),
        help='Neo4j connection URI (overrides config.json, env: NEO4J_URI)'
    )

    parser.add_argument(
        '--neo4j-database',
        default=os.getenv('NEO4J_DATABASE'),
        help='Neo4j database name (overrides config.json, env: NEO4J_DATABASE)'
    )

    parser.add_argument(
        '--neo4j-username',
        default=os.getenv('NEO4J_USERNAME'),
        help='Neo4j username (overrides config.json, env: NEO4J_USERNAME)'
    )

    parser.add_argument(
        '--neo4j-password',
        default=os.getenv('NEO4J_PASSWORD'),
        help='Neo4j password (overrides config.json, env: NEO4J_PASSWORD)'
    )

    parser.add_argument(
        '--no-neo4j',
        action='store_true',
        help='Skip Neo4j connection, use CloudMapper data only'
    )

    parser.add_argument(
        '--format',
        choices=['plantuml', 'mermaid', 'both'],
        default='both',
        help='Diagram format to generate (default: both)'
    )

    parser.add_argument(
        '--environment',
        default=None,
        help='highlevel_4p1: render a single Environment tag value (bypasses config environments)'
    )

    parser.add_argument(
        '--project',
        default=None,
        help='highlevel_4p1: Project tag value (required with --environment if config unset)'
    )

    return parser.parse_args()


def get_account_info(account_name: str) -> tuple[str, str]:
    """Get account ID and display name from config.json (repo root).

    Args:
        account_name: Account name from --account argument

    Returns:
        Tuple of (account_id, account_display_name)
    """
    import json

    # config.json is in the same directory as this script (repo root)
    script_dir = Path(__file__).parent
    config_file = script_dir / "config.json"
    default_id = ""

    if not config_file.exists():
        logger.warning(f"Config file not found: {config_file}")
        return default_id, account_name

    try:
        with open(config_file) as f:
            data = json.load(f)

        for account in data.get("accounts", []):
            if account.get("name") == account_name:
                account_id = account.get("id", default_id)
                return account_id, account_name

        logger.warning(f"Account '{account_name}' not found in config.json")
        return default_id, account_name

    except (json.JSONDecodeError, IOError) as e:
        logger.warning(f"Error reading config.json: {e}")
        return default_id, account_name


def get_available_regions(account_dir: Path) -> list:
    """Discover all available regions in the account data directory.

    Returns sorted list of region subdirectories (excluding non-region files).
    """
    if not account_dir.exists():
        return []

    regions = []
    for item in account_dir.iterdir():
        if item.is_dir() and item.name not in ('.git', '.github'):
            # Exclude known non-region files/directories
            if item.name not in ('describe-regions.json', 'public_nodes.json'):
                regions.append(item.name)

    return sorted(regions)


def main():
    """Main entry point."""
    args = parse_args()

    # Get account info from config.json
    account_id, account_name = get_account_info(args.account)
    logger.info(f"Processing account: {account_name} (ID: {account_id})")

    # Set up paths
    account_dir = Path(args.account_dir) / args.account

    if not account_dir.exists():
        logger.error(f"Account data directory not found: {account_dir}")
        sys.exit(1)

    # Determine which regions to process
    if args.region == 'all':
        regions = get_available_regions(account_dir)
        if not regions:
            logger.error(f"No regions found in {account_dir}")
            sys.exit(1)
        logger.info(f"Processing {len(regions)} regions: {', '.join(regions)}")
    else:
        regions = [args.region]
        logger.info(f"Processing single region: {args.region}")

    # Store resource type for use inside and outside region loop
    resource_type = args.type

    # Process each region
    for region in regions:
        logger.info(f"--- Processing region: {region} ---")

        region_output_dir = Path(args.output_dir) / args.account / region
        region_output_dir.mkdir(parents=True, exist_ok=True)

        # Load account data for this region
        logger.info(f"Loading data for account: {args.account}, region: {region}")
        account_data = load_account_data(
            account_name=args.account,
            account_dir=account_dir,
            use_neo4j=not args.no_neo4j,
            neo4j_uri=args.neo4j_uri,
            neo4j_database=args.neo4j_database,
            neo4j_username=args.neo4j_username,
            neo4j_password=args.neo4j_password,
            region=region
        )

        # Check if any resources exist in this region
        has_resources = (
            bool(account_data.instances) or
            bool(account_data.ecs_clusters) or
            bool(account_data.eks_clusters)
        )

        # If no resources from CloudMapper data but Neo4j is available,
        # check if Neo4j has resources for this region
        if not has_resources and not args.no_neo4j:
            from inventory_shared.cartography_loader import connect_to_neo4j
            from inventory_shared.config_loader import get_account_neo4j_config

            if args.neo4j_uri:
                conn = connect_to_neo4j(
                    uri=args.neo4j_uri,
                    database=args.neo4j_database or "neo4j",
                    username=args.neo4j_username or "",
                    password=args.neo4j_password or ""
                )
            else:
                check_config = get_account_neo4j_config(args.account)
                conn = connect_to_neo4j(
                    uri=check_config.uri,
                    database=check_config.database,
                    username=check_config.username,
                    password=check_config.password
                )
            if conn and conn.connected:
                try:
                    # Quick check for any resources in this region from Neo4j
                    check_query = """
                    MATCH (a:AWSAccount {id: $account_id})-[:RESOURCE]->(v:AWSVpc)
                    WHERE v.region = $region
                    OPTIONAL MATCH (i:EC2Instance)-[:PART_OF_SUBNET]->(:EC2Subnet)-[:MEMBER_OF_AWS_VPC]->(v)
                    OPTIONAL MATCH (ecs:ECSCluster)-[:MEMBER_OF_AWS_VPC]->(v)
                    OPTIONAL MATCH (eks:EKSCluster)-[:MEMBER_OF_AWS_VPC]->(v)
                    RETURN count(DISTINCT i) + count(DISTINCT ecs) + count(DISTINCT eks) as resource_count
                    """
                    result = conn.run_query(check_query, {
                        "account_id": account_id,
                        "region": region
                    })
                    if result and result[0].get('resource_count', 0) > 0:
                        has_resources = True
                        logger.info(f"Found {result[0].get('resource_count')} resources in Neo4j for region {region}")
                finally:
                    conn.close()

        if not has_resources:
            logger.info(f"No resources found in region {region}, skipping")
            # Remove empty region directory (ignore if not empty)
            if region_output_dir.exists():
                try:
                    region_output_dir.rmdir()
                except OSError:
                    # Directory not empty, leave it alone
                    pass
            continue

        # Track neo4j connection status
        neo4j_connected = bool(account_data.eks_clusters) or any(
            i.iam_role for i in account_data.instances.values()
        )

        # Track which resource types have content for cleanup
        created_dirs = set()

        # Generate documentation based on type
        if resource_type in ('instances', 'all'):
            if account_data.instances:
                logger.info("Generating EC2 instance documentation...")
                instances_dir = region_output_dir / 'instances'
                instances_dir.mkdir(exist_ok=True)
                if _generate_instance_docs(
                    account_data, instances_dir, args.format, neo4j_connected
                ):
                    created_dirs.add('instances')
                else:
                    # Remove empty instances directory
                    try:
                        instances_dir.rmdir()
                    except OSError:
                        pass
            else:
                logger.info("No EC2 instances found in this region")

        if resource_type in ('ecs', 'all'):
            if account_data.ecs_clusters:
                logger.info("Generating ECS cluster documentation...")
                ecs_dir = region_output_dir / 'ecs'
                ecs_dir.mkdir(exist_ok=True)
                if _generate_ecs_docs(
                    account_data, ecs_dir, args.format, neo4j_connected
                ):
                    created_dirs.add('ecs')
                else:
                    # Remove empty ecs directory
                    try:
                        ecs_dir.rmdir()
                    except OSError:
                        pass
            else:
                logger.info("No ECS clusters found in this region")

        # VPC overview - processes all regions at once after region loop
        if resource_type == 'vpc_overview':
            # Skip per-region processing, handle after all regions
            pass

        # Clean up empty resource type directories
        for dir_name in ['instances', 'ecs']:
            dir_path = region_output_dir / dir_name
            if dir_path.exists() and dir_name not in created_dirs:
                # Only remove if empty (not just if not created this run)
                try:
                    dir_path.rmdir()
                except OSError:
                    # Directory not empty, leave it alone
                    pass

        # Remove region directory if it became empty
        if region_output_dir.exists() and not any(region_output_dir.iterdir()):
            region_output_dir.rmdir()

        logger.info(f"Region {region} complete")

    # Generate VPC overview diagrams (processes all regions)
    if resource_type == 'vpc_overview' or resource_type == 'all':
        logger.info("Generating VPC overview documentation...")
        # Pass the full output path including account name
        vpc_output_dir = Path(args.output_dir) / account_name

        render_vpc_overview_pages(
            account_dir=account_dir,
            output_dir=vpc_output_dir,
            account_name=account_name,
            account_id=account_id,
            diagram_format=args.format,
            neo4j_uri=args.neo4j_uri,
            neo4j_database=args.neo4j_database,
            neo4j_username=args.neo4j_username,
            neo4j_password=args.neo4j_password
        )
        logger.info(f"VPC overview documentation generated: {vpc_output_dir / 'vpc_overview'}")

    # Generate resource overview (processes all regions via Neo4j)
    if resource_type == 'resource_overview' or resource_type == 'all':
        logger.info("Generating resource overview documentation...")

        base_output_dir = Path(args.output_dir) / account_name

        compute_resource_overview(
            account_dir=account_dir,
            output_dir=base_output_dir,
            account_name=account_name,
            account_id=account_id,
            neo4j_uri=args.neo4j_uri,
            neo4j_database=args.neo4j_database,
            neo4j_username=args.neo4j_username,
            neo4j_password=args.neo4j_password
        )
        logger.info(f"Resource overview documentation generated: {base_output_dir / 'resource_overview.md'}")

    # Generate organizations page and diagrams
    if resource_type == 'all':
        logger.info("Generating organizations documentation...")
        org_output_dir = Path(args.output_dir) / account_name

        render_organizations_page(
            account_name=account_name,
            account_dir=account_dir,
            output_dir=org_output_dir,
            format_type=args.format,
            account_id=account_id
        )
        logger.info(f"Organizations documentation generated: {org_output_dir / 'organizations.md'}")

    # Generate high-level 4+1 documentation (highlevel_4p1) — tag-driven, not per-region
    if resource_type == 'highlevel_4p1':
        logger.info("Generating highlevel_4p1 documentation...")
        from inventory_shared.template_context import render_highlevel_4p1_pages
        from inventory_shared.config_loader import get_highlevel_environments
        if args.no_neo4j:
            logger.error("highlevel_4p1 requires the Cartography Neo4j graph; cannot run with --no-neo4j.")
        else:
            if args.environment:
                env_list = [{"name": args.environment, "project": args.project or "",
                             "region": "", "account": args.account}]
            else:
                env_list = [{"name": e.name, "region": e.region, "account": e.account, "project": e.project}
                            for e in get_highlevel_environments(account_name=args.account)]
            hl_output_dir = Path(args.output_dir) / args.account
            run_summary = []
            for env in env_list:
                project = env.get("project") or args.project or ""
                if not project:
                    logger.warning(f"Skipping environment {env['name']}: no project.")
                    continue
                render_highlevel_4p1_pages(
                    env=env["name"], project=project, account_name=args.account,
                    account_dir=account_dir, output_dir=hl_output_dir,
                    diagram_format=args.format,
                    neo4j_uri=args.neo4j_uri, neo4j_database=args.neo4j_database,
                    neo4j_username=args.neo4j_username, neo4j_password=args.neo4j_password,
                    run_summary=run_summary,
                )
            for s in run_summary:
                logger.info(f"  {s['environment']}/{s['project']}: "
                            f"found={s.get('found')} rendered={s.get('rendered')} "
                            f"invalid={s.get('invalid')}")
        logger.info(f"highlevel_4p1 documentation generated: {Path(args.output_dir) / args.account / 'highlevel_4p1'}")

    logger.info(f"All documentation generated: {Path(args.output_dir) / args.account}")


def _generate_instance_docs(account_data, output_dir, format_type, neo4j_connected):
    """Generate instance diagrams and documentation.

    Returns True if any files were created, False otherwise.
    """
    from inventory_shared.diagram_generators import group_instances_by_vpc

    # Group instances by VPC
    vpc_groups = group_instances_by_vpc(account_data)

    files_created = 0
    for vpc_id, instances in vpc_groups.items():
        if not instances:
            continue

        vpc = account_data.vpcs.get(vpc_id)
        base_name = f"instances_{vpc_id}" if vpc_id else "instances_default"

        # Generate diagrams
        if format_type in ('plantuml', 'both'):
            plantuml = generate_instance_plantuml(account_data, vpc_id)
            (output_dir / f"{base_name}.puml").write_text(plantuml)
            files_created += 1

        if format_type in ('mermaid', 'both'):
            mermaid = generate_instance_mermaid(account_data, vpc_id)
            (output_dir / f"{base_name}.mmd").write_text(mermaid)
            files_created += 1

        # Generate markdown documentation
        markdown = write_instance_documentation(
            account_data, vpc_id, output_dir, format_type, neo4j_connected
        )
        (output_dir / f"{base_name}.md").write_text(markdown)
        files_created += 1

    logger.info(f"Generated documentation for {len(vpc_groups)} VPCs")
    return files_created > 0


def _generate_ecs_docs(account_data, output_dir, format_type, neo4j_connected):
    """Generate ECS diagrams and documentation.

    Returns True if any files were created, False otherwise.
    """
    files_created = 0
    for cluster_name, cluster in account_data.ecs_clusters.items():
        base_name = f"ecs_{cluster_name}"

        # Generate diagrams
        if format_type in ('plantuml', 'both'):
            plantuml = generate_ecs_plantuml(account_data, cluster_name)
            (output_dir / f"{base_name}.puml").write_text(plantuml)
            files_created += 1

        if format_type in ('mermaid', 'both'):
            mermaid = generate_ecs_mermaid(account_data, cluster_name)
            (output_dir / f"{base_name}.mmd").write_text(mermaid)
            files_created += 1

        # Generate markdown documentation
        markdown = write_ecs_documentation(
            account_data, cluster_name, output_dir, format_type, neo4j_connected
        )
        (output_dir / f"{base_name}.md").write_text(markdown)
        files_created += 1

    logger.info(f"Generated documentation for {len(account_data.ecs_clusters)} ECS clusters")
    return files_created > 0



if __name__ == '__main__':
    main()
