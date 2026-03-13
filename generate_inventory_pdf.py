#!/usr/bin/env python3
"""
generate_inventory_pdf.py

AWS Inventory PDF Merger

Merges generated PDF documentation from inventory_documentation/<account_name>
into a single <account-name>.pdf file using pdfunite.

Merge order:
1. organizations.pdf
2. resource_overview.pdf
3. Per region (sorted):
   - vpc_overview/<vpc_id>/<vpc_id>.pdf
   - instances/instances_<vpc_id>.pdf
"""

import argparse
import logging
import shutil
import subprocess
import sys
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(levelname)s: %(message)s'
)
logger = logging.getLogger(__name__)

# ANSI color codes for terminal output
YELLOW = '\033[93m'
RESET = '\033[0m'


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Merge AWS inventory PDFs into a single document",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Merge all PDFs for demo account
  python generate_inventory_pdf.py --account demo

  # Merge with custom output directory
  python generate_inventory_pdf.py --account demo --inventory-dir inventory_documentation

  # Specify output file location
  python generate_inventory_pdf.py --account demo --output /tmp/demo-inventory.pdf
        """
    )

    parser.add_argument(
        '--account',
        required=True,
        help='Account name (must match directory name under inventory_documentation/)'
    )

    parser.add_argument(
        '--inventory-dir',
        default='inventory_documentation',
        help='Base directory for generated documentation (default: inventory_documentation)'
    )

    parser.add_argument(
        '--output',
        help=f'Output PDF file path (default: <account>.pdf in current directory)'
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


def get_available_regions(account_base_dir: Path) -> list:
    """Discover all available region directories in the account documentation.

    Returns sorted list of region subdirectories.
    """
    if not account_base_dir.exists():
        return []

    regions = []
    for item in account_base_dir.iterdir():
        if item.is_dir() and item.name not in ('.git', '.github', 'organizations'):
            # Check if it looks like a region directory (contains subdirs)
            if any(item.iterdir()):
                regions.append(item.name)

    return sorted(regions)


def check_pdf_exists(pdf_path: Path, markdown_path: Path | None = None) -> bool:
    """Check if PDF exists, warn if markdown exists but PDF doesn't.

    Args:
        pdf_path: Path to the PDF file
        markdown_path: Optional path to corresponding markdown file

    Returns:
        True if PDF exists, False otherwise
    """
    if pdf_path.exists():
        return True

    if markdown_path and markdown_path.exists():
        logger.warning(
            f"{YELLOW}PDF not found: {pdf_path} (but markdown exists: {markdown_path}){RESET}"
        )
    return False


def collect_pdfs(account_dir: Path) -> list[Path]:
    """Collect all PDF files in the correct merge order.

    Args:
        account_dir: Base directory for the account (e.g., inventory_documentation/outlogic)

    Returns:
        List of PDF file paths in merge order
    """
    pdfs = []

    # 1. organizations.pdf
    org_pdf = account_dir / "organizations.pdf"
    org_md = account_dir / "organizations.md"
    if check_pdf_exists(org_pdf, org_md):
        pdfs.append(org_pdf)

    # 2. resource_overview.pdf
    res_pdf = account_dir / "resource_overview.pdf"
    res_md = account_dir / "resource_overview.md"
    if check_pdf_exists(res_pdf, res_md):
        pdfs.append(res_pdf)

    # 3. Per region: vpc_overview then instances
    regions = get_available_regions(account_dir)
    logger.info(f"Processing {len(regions)} regions: {', '.join(regions)}")

    for region in sorted(regions):
        region_dir = account_dir / region

        # vpc_overview PDFs
        vpc_overview_dir = region_dir / "vpc_overview"
        if vpc_overview_dir.exists():
            # Find all vpc subdirectories
            vpc_dirs = sorted([d for d in vpc_overview_dir.iterdir() if d.is_dir()])
            for vpc_dir in vpc_dirs:
                vpc_pdf = vpc_dir / f"{vpc_dir.name}.pdf"
                vpc_md = vpc_dir / f"{vpc_dir.name}.md"
                if check_pdf_exists(vpc_pdf, vpc_md):
                    pdfs.append(vpc_pdf)

        # instances PDFs
        instances_dir = region_dir / "instances"
        if instances_dir.exists():
            # Find all instances markdown files to check for missing PDFs
            instance_mds = sorted(instances_dir.glob("instances_*.md"))
            for instance_md in instance_mds:
                instance_pdf = instance_md.with_suffix(".pdf")
                if check_pdf_exists(instance_pdf, instance_md):
                    pdfs.append(instance_pdf)

        # ecs PDFs (if any)
        ecs_dir = region_dir / "ecs"
        if ecs_dir.exists():
            # Find all ECS markdown files to check for missing PDFs
            ecs_mds = sorted(ecs_dir.glob("ecs_*.md"))
            for ecs_md in ecs_mds:
                ecs_pdf = ecs_md.with_suffix(".pdf")
                if check_pdf_exists(ecs_pdf, ecs_md):
                    pdfs.append(ecs_pdf)

    return pdfs


def merge_pdfs(pdf_list: list[Path], output_path: Path) -> bool:
    """Merge PDFs using pdfunite.

    Args:
        pdf_list: List of PDF files to merge
        output_path: Output PDF file path

    Returns:
        True if successful, False otherwise
    """
    if not pdf_list:
        logger.error("No PDF files found to merge")
        return False

    logger.info(f"Merging {len(pdf_list)} PDFs into: {output_path}")

    # Check if pdfunite is available
    if not shutil.which("pdfunite"):
        logger.error("pdfunite not found. Install with: sudo apt-get install poppler-utils")
        return False

    # Build pdfunite command
    cmd = ["pdfunite"] + [str(p) for p in pdf_list] + [str(output_path)]

    # Show progress for first few and last few PDFs
    logger.info("PDFs to merge:")
    for pdf in pdf_list[:3]:
        logger.info(f"  - {pdf.relative_to(pdf.parents[2])}")  # Show relative path
    if len(pdf_list) > 6:
        logger.info(f"  ... and {len(pdf_list) - 6} more")
    for pdf in pdf_list[-3:]:
        if len(pdf_list) > 3:
            logger.info(f"  - {pdf.relative_to(pdf.parents[2])}")

    try:
        subprocess.run(cmd, check=True)
        logger.info(f"Successfully created: {output_path}")
        return True
    except subprocess.CalledProcessError as e:
        logger.error(f"Failed to merge PDFs: {e}")
        return False


def main():
    """Main entry point."""
    args = parse_args()

    # Get account info from config.json
    account_id, account_name = get_account_info(args.account)
    logger.info(f"Processing account: {account_name} (ID: {account_id})")

    # Set up paths
    inventory_base = Path(args.inventory_dir)
    account_dir = inventory_base / args.account

    if not account_dir.exists():
        logger.error(f"Account directory not found: {account_dir}")
        logger.info(f"Available directories in {inventory_base}:")
        for item in inventory_base.iterdir():
            if item.is_dir():
                logger.info(f"  - {item.name}")
        sys.exit(1)

    # Determine output path
    if args.output:
        output_path = Path(args.output)
    else:
        output_path = Path(f"{args.account}.pdf")

    # Collect PDFs in merge order
    pdfs = collect_pdfs(account_dir)

    if not pdfs:
        logger.error(f"No PDF files found in {account_dir}")
        logger.info("Tip: Run 'make render-pdf' to generate PDFs from markdown files")
        sys.exit(1)

    # Merge PDFs
    if merge_pdfs(pdfs, output_path):
        logger.info(f"Done! Output: {output_path} ({output_path.stat().st_size} bytes)")
    else:
        sys.exit(1)


if __name__ == '__main__':
    main()
