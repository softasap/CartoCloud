"""
PlantUML stdlib scanner.

Scans PlantUML stdlib repositories and extracts object definitions from
.puml files.
"""

import re
import time
from pathlib import Path

from cartocloud.builders.plantuml.models import (
    IncludePath,
    LibraryName,
    ObjectDefinition,
    ObjectName,
    ParseError,
    ScanResult,
)


class PlantUMLScanner:
    """Scanner for PlantUML stdlib directories."""

    _DEFINE_PATTERN = re.compile(r"!define\s+(\w+)\(([^)]*)\)")
    _COMMON_PATTERNS = [
        "Common.puml",
        "common.puml",
        "Common",
        "AWSCommon.puml",
    ]

    def __init__(
        self,
        stdlib_path: Path,
        library: LibraryName,
        final_patterns: list[str] | None = None,
    ) -> None:
        """Initialize scanner.

        Args:
            stdlib_path: Path to plantuml-stdlib root directory
            library: Library name to scan
            final_patterns: List of regex patterns for "final" classes that
                cannot contain children. If empty or None, all classes are
                considered potential containers (is_container=True).

        Raises:
            ValueError: If library is not supported
        """
        supported: list[LibraryName] = ["awslib20", "awslib14", "aws", "classy-c4"]
        if library not in supported:
            msg = f"Unsupported library: {library}. Supported: {supported}"
            raise ValueError(msg)

        self.stdlib_path = stdlib_path
        self.library = library
        self.final_patterns = final_patterns or []

    def scan(self) -> ScanResult:
        """Scan the library and extract all object definitions.

        Returns:
            ScanResult containing all found objects and metadata

        Raises:
            FileNotFoundError: If library directory not found
            ParseError: If .puml file cannot be parsed
        """
        start_time = time.perf_counter()

        # Verify library directory exists
        lib_root = self.stdlib_path / "stdlib" / self.library
        if not lib_root.exists():
            msg = f"Library directory not found: {lib_root}"
            raise FileNotFoundError(msg)

        # Detect common files
        common_files = self._detect_common_files(lib_root)

        # Scan all .puml files
        objects: dict[ObjectName, ObjectDefinition] = {}

        for puml_file in lib_root.rglob("*.puml"):
            # Skip all.puml files
            if puml_file.name == "all.puml":
                continue

            try:
                file_objects = self._extract_objects_from_file(puml_file)
                for obj in file_objects:
                    existing = objects.get(obj.name)
                    if existing:
                        # Keep the one with more parameters (more complete)
                        if obj.max_params > existing.max_params:
                            objects[obj.name] = obj
                    else:
                        objects[obj.name] = obj
            except ParseError:
                raise
            except Exception as e:
                msg = f"Error parsing {puml_file}: {e}"
                raise ParseError(msg) from e

        duration = time.perf_counter() - start_time

        return ScanResult(
            library=self.library,
            objects=objects,
            common_files=common_files,
            scan_duration=duration,
        )

    def _parse_define_statement(self, line: str) -> tuple[ObjectName, int] | None:
        """Parse a !define statement to extract name and parameter count.

        Args:
            line: Line from .puml file

        Returns:
            Tuple of (object_name, parameter_count) or None if not a define
        """
        match = self._DEFINE_PATTERN.match(line.strip())
        if not match:
            return None

        name = match.group(1)
        params_str = match.group(2)
        param_count = len([p.strip() for p in params_str.split(",") if p.strip()])

        return name, param_count

    def _extract_objects_from_file(self, puml_file: Path) -> list[ObjectDefinition]:
        """Extract all object definitions from a single .puml file.

        Args:
            puml_file: Path to .puml file

        Returns:
            List of ObjectDefinitions
        """
        objects: list[ObjectDefinition] = []
        param_counts: dict[ObjectName, list[int]] = {}

        content = puml_file.read_text()

        for line in content.splitlines():
            result = self._parse_define_statement(line)
            if result:
                name, count = result
                if name not in param_counts:
                    param_counts[name] = []
                param_counts[name].append(count)

        # Create ObjectDefinitions from collected data
        for name, counts in param_counts.items():
            min_params = min(counts)
            max_params = max(counts)

            include_path = self._generate_include_path(puml_file)

            # Determine if this is a Participant variant
            is_participant = name.endswith("Participant")

            # Determine if this is a container
            # By default, all objects are potential containers (is_container=True)
            # Only set to False if the object name matches a "final" pattern
            is_container = True
            for pattern in self.final_patterns:
                if re.match(pattern, name):
                    is_container = False
                    break

            # Detect base type from expansion (heuristic)
            base_type = self._detect_base_type(content, name)

            obj = ObjectDefinition(
                name=name,
                include_path=include_path,
                library=self.library,
                min_params=min_params,
                max_params=max_params,
                base_type=base_type,
                is_participant=is_participant,
                is_container=is_container,
            )
            objects.append(obj)

        return objects

    def _generate_include_path(self, puml_file: Path) -> IncludePath:
        """Generate include path from file path.

        Args:
            puml_file: Path to .puml file

        Returns:
            Include path string (e.g., "awslib20/Compute/EC2")
        """
        rel_path = puml_file.relative_to(self.stdlib_path / "stdlib" / self.library)
        return str(rel_path.with_suffix(""))

    def _detect_base_type(self, content: str, name: str) -> str | None:
        """Detect base macro type from content.

        Args:
            content: File content
            name: Object name

        Returns:
            Base type or None
        """
        # Look for the define with the most parameters
        for line in content.splitlines():
            if f"!define {name}(" in line:
                if "AWSEntity" in line:
                    return "AWSEntity"
                if "AWSParticipant" in line:
                    return "AWSParticipant"
                if "AWSGroup" in line:
                    return "AWSGroup"
        return None

    def _detect_common_files(self, lib_root: Path) -> list[IncludePath]:
        """Detect common dependency files for this library.

        Args:
            lib_root: Library root directory

        Returns:
            List of common file include paths (without .puml extension)
        """
        common: list[IncludePath] = []

        # Check for known common files in root
        for pattern in self._COMMON_PATTERNS:
            for file in lib_root.glob(pattern):
                rel_path = file.relative_to(lib_root)
                # Remove .puml extension for include path
                # PlantUML stdlib includes do NOT include the .puml extension
                # e.g., !include <awslib20/AWSCommon> not !include <awslib20/AWSCommon.puml>
                rel_path_no_ext = rel_path.with_suffix("")
                common.append(f"{self.library}/{rel_path_no_ext}")

        return common
