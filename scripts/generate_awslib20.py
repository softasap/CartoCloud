#!/usr/bin/env python3
"""
Generate Python classes from PlantUML stdlib.

This script scans the PlantUML stdlib repository and generates Python
dataclass hierarchies for use in diagram building.
"""

from pathlib import Path

from cartocloud.builders.plantuml.generator import PythonClassGenerator
from cartocloud.builders.plantuml.scanner import PlantUMLScanner


def main() -> None:
    """Run the scanner and generator."""
    # Paths
    stdlib_path = Path("/home/slavko/tmp/PLANTUML/plantuml-stdlib")
    output_path = Path(
        "/home/slavko/personal/DEVOPS_EXPERIMENTS/CartoCloud/CartoCloud/src/cartocloud/builders/plantuml/stdlib"
    )
    library = "awslib20"

    print(f"Scanning PlantUML stdlib: {stdlib_path}")
    print(f"Library: {library}")
    print(f"Output: {output_path}")
    print()

    # Run scanner
    scanner = PlantUMLScanner(stdlib_path=stdlib_path, library=library)
    scan_result = scanner.scan()

    print(f"Scan complete!")
    print(f"  Found {len(scan_result.objects)} objects")
    print(f"  Common files: {scan_result.common_files}")
    print(f"  Duration: {scan_result.scan_duration:.2f}s")
    print()

    # Print some sample objects
    print("Sample objects found:")
    for name, obj in list(scan_result.objects.items())[:10]:
        print(f"  - {name}: {obj.include_path} (params: {obj.min_params}-{obj.max_params})")
    if len(scan_result.objects) > 10:
        print(f"  ... and {len(scan_result.objects) - 10} more")
    print()

    # Run generator
    print("Generating Python classes...")
    generator = PythonClassGenerator(output_path=output_path)
    generator.generate(scan_result, force=True)

    print("Generation complete!")
    print()
    print("Directory structure:")
    print_tree(output_path / library, max_depth=3)


def print_tree(directory: Path, max_depth: int = 3, current_depth: int = 0) -> None:
    """Print directory tree structure.

    Args:
        directory: Directory to print
        max_depth: Maximum depth to recurse
        current_depth: Current depth (used internally)
    """
    if current_depth >= max_depth:
        return

    prefix = "  " * current_depth
    for item in sorted(directory.iterdir()):
        if item.is_dir():
            print(f"{prefix}{item.name}/")
            print_tree(item, max_depth, current_depth + 1)
        else:
            print(f"{prefix}{item.name}")


if __name__ == "__main__":
    main()
