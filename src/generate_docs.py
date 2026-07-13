#!/usr/bin/env python3
"""
generate_docs.py

Main CLI entry point for generating AWS infrastructure documentation
using Jinja2 templates.

Replaces generate_inventory_docs.py with template-based approach.
"""

import argparse
import logging
import os
import sys
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Generate AWS infrastructure documentation using Jinja2 templates",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate all documentation for demo account
  python src/generate_docs.py --account demo

  # Generate only organization and network pages
  python src/generate_docs.py --account demo --type organizations --type networks

  # Generate only PlantUML diagrams
  python src/generate_docs.py --account demo --format plantuml

  # Generate for specific region
  python src/generate_docs.py --account demo --region us-east-1

  # Custom output directory
  python src/generate_docs.py --account demo --output-dir docs/

  # Skip Neo4j integration
  python src/generate_docs.py --account demo --no-neo4j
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
        choices=['organizations', 'regions', 'networks', 'instances', 'vpc_overview', 'ecs_clusters', 'all'],
        action='append',
        help='Documentation type(s) to generate. Can be specified multiple times. (default: all)'
    )

    parser.add_argument(
        '--region',
        default='all',
        help='AWS region to process (default: all regions)'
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

    return parser.parse_args()


def main():
    """Main entry point."""
    args = parse_args()

    # Set up paths
    account_dir = Path(args.account_dir) / args.account
    output_dir = Path(args.output_dir) / args.account

    if not account_dir.exists():
        logger.error(f"Account data directory not found: {account_dir}")
        sys.exit(1)

    # Load account ID from config.json
    import json
    account_id = None
    config_path = Path('config.json')
    if config_path.exists():
        with open(config_path) as f:
            config = json.load(f)
            for acc in config.get('accounts', []):
                if acc.get('name') == args.account:
                    account_id = acc.get('id')
                    break
        if account_id:
            logger.info(f"Found account ID: {account_id}")
        else:
            logger.warning(f"Account '{args.account}' not found in config.json")

    # Disable Neo4j if flag is set
    if args.no_neo4j:
        from inventory_shared.cartography_loader import disable_neo4j
        disable_neo4j()

    # Determine which types to generate
    doc_types = args.type if args.type else ['all']

    # Expand 'all' to all types
    if 'all' in doc_types:
        doc_types = ['organizations', 'regions', 'networks', 'instances', 'vpc_overview', 'ecs_clusters']

    logger.info(f"Generating documentation types: {', '.join(doc_types)}")
    logger.info(f"Output directory: {output_dir}")

    # Import template context functions
    from inventory_shared.template_context import (
        render_organizations_page,
        render_organization_diagrams,
        render_networks_page,
        render_network_diagrams,
        render_instances_page,
        render_instance_diagrams,
        render_regions_page,
        render_vpc_overview_pages,
        render_ecs_cluster_pages,
    )

    # Generate each requested type
    for doc_type in doc_types:
        logger.info(f"--- Generating {doc_type} ---")

        if doc_type == 'organizations':
            try:
                render_organizations_page(
                    account_name=args.account,
                    account_dir=account_dir,
                    output_dir=output_dir,
                )
                render_organization_diagrams(
                    account_name=args.account,
                    account_dir=account_dir,
                    output_dir=output_dir,
                    format_type=args.format,
                )
                logger.info(f"✓ Generated organizations.md and diagrams")
            except Exception as e:
                logger.error(f"Failed to generate organizations: {e}")

        elif doc_type == 'regions':
            try:
                render_regions_page(
                    account_dir=account_dir,
                    output_dir=output_dir,
                    account_name=args.account,
                )
                logger.info(f"✓ Generated regions.md")
            except Exception as e:
                logger.error(f"Failed to generate regions: {e}")

        elif doc_type == 'networks':
            try:
                render_networks_page(
                    account_name=args.account,
                    account_dir=account_dir,
                    output_dir=output_dir,
                )
                render_network_diagrams(
                    account_name=args.account,
                    account_dir=account_dir,
                    output_dir=output_dir,
                    format_type=args.format,
                )
                logger.info(f"✓ Generated networks.md and diagrams")
            except Exception as e:
                logger.error(f"Failed to generate networks: {e}")

        elif doc_type == 'instances':
            try:
                # Determine region to use
                region = args.region if args.region != 'all' else 'us-east-1'
                logger.info(f"Using region: {region} (use --region to specify)")

                render_instances_page(
                    account_dir=account_dir,
                    output_dir=output_dir,
                    account_name=args.account,
                    region=region,
                    neo4j_uri=args.neo4j_uri,
                    neo4j_database=args.neo4j_database,
                    neo4j_username=args.neo4j_username,
                    neo4j_password=args.neo4j_password,
                )
                render_instance_diagrams(
                    account_dir=account_dir,
                    output_dir=output_dir,
                    region=region,
                    diagram_format=args.format,
                )
                logger.info(f"✓ Generated instances.md and diagrams")
            except Exception as e:
                logger.error(f"Failed to generate instances: {e}")

        elif doc_type == 'vpc_overview':
            try:
                render_vpc_overview_pages(
                    account_name=args.account,
                    account_dir=account_dir,
                    output_dir=output_dir,
                    account_id=account_id,
                    neo4j_uri=args.neo4j_uri,
                    neo4j_database=args.neo4j_database,
                    neo4j_username=args.neo4j_username,
                    neo4j_password=args.neo4j_password,
                    diagram_format=args.format,
                )
                logger.info(f"✓ Generated vpc_overview pages and diagrams")
            except Exception as e:
                logger.error(f"Failed to generate vpc_overview: {e}")

        elif doc_type == 'ecs_clusters':
            try:
                # Get all regions with ECS clusters
                from inventory_shared.cloudmapper_loader import load_cloudmapper_ecs_clusters

                regions = []
                for item in account_dir.iterdir():
                    if item.is_dir() and not item.name.startswith('.'):
                        regions.append(item.name)

                # Generate ECS cluster documentation for each region
                for region in regions:
                    clusters_dict = load_cloudmapper_ecs_clusters(account_dir, region)
                    if not clusters_dict:
                        continue

                    for cluster_name in clusters_dict.keys():
                        render_ecs_cluster_pages(
                            account_dir=account_dir,
                            output_dir=output_dir,
                            account_name=args.account,
                            cluster_name=cluster_name,
                            region=region,
                            diagram_format=args.format,
                            neo4j_uri=args.neo4j_uri,
                            neo4j_database=args.neo4j_database,
                            neo4j_username=args.neo4j_username,
                            neo4j_password=args.neo4j_password,
                        )

                logger.info(f"✓ Generated ecs_clusters pages and diagrams")
            except Exception as e:
                logger.error(f"Failed to generate ecs_clusters: {e}")

    logger.info(f"\nDocumentation generated: {output_dir}")
    logger.info("Next steps:")
    logger.info("  - Review generated markdown files")
    logger.info("  - Render PlantUML diagrams: plantuml -tsvg <diagram>.puml")
    logger.info("  - View Mermaid diagrams in supported markdown viewers")


if __name__ == '__main__':
    main()
