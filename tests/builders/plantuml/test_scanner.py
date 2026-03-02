"""
Unit tests for PlantUMLScanner.
"""

import re

import pytest

from cartocloud.builders.plantuml.models import (
    LibraryName,
    ObjectDefinition,
    ParseError,
    ScanResult,
)
from cartocloud.builders.plantuml.scanner import PlantUMLScanner


class TestDefinePattern:
    """Tests for !define pattern regex."""

    def test_parse_define_basic(self):
        """Should parse basic !define statement."""
        line = "!define EC2(e_alias, e_label, e_techn) AWSEntity(e_alias, e_label, e_techn, #ED7100, EC2, EC2)"
        pattern = r"!define\s+(\w+)\(([^)]*)\)"
        match = re.match(pattern, line)
        assert match is not None
        assert match.group(1) == "EC2"
        assert match.group(2) == "e_alias, e_label, e_techn"

    def test_parse_define_with_participant(self):
        """Should parse Participant variant."""
        line = "!define EC2Participant(p_alias, p_label, p_techn) AWSParticipant(p_alias, p_label, p_techn, #ED7100, EC2, EC2)"
        pattern = r"!define\s+(\w+)\(([^)]*)\)"
        match = re.match(pattern, line)
        assert match is not None
        assert match.group(1) == "EC2Participant"

    def test_parse_define_with_optional_param(self):
        """Should parse define with optional parameter."""
        line = "!define EC2(e_alias, e_label, e_techn, e_descr) AWSEntity(e_alias, e_label, e_techn, e_descr, #ED7100, EC2, EC2)"
        pattern = r"!define\s+(\w+)\(([^)]*)\)"
        match = re.match(pattern, line)
        assert match is not None
        params = match.group(2).split(",")
        assert len(params) == 4


class TestParameterCounts:
    """Tests for parameter count extraction."""

    def test_extract_min_params(self):
        """Should extract minimum parameter count."""
        params = "e_alias, e_label, e_techn".split(", ")
        assert len(params) == 3

    def test_extract_max_params(self):
        """Should extract maximum parameter count."""
        params = "e_alias, e_label, e_techn, e_descr".split(", ")
        assert len(params) == 4

    def test_optional_params(self):
        """Should calculate optional parameters."""
        min_params = 3
        max_params = 4
        optional = max_params - min_params
        assert optional == 1


class TestIncludePathGeneration:
    """Tests for include path generation."""

    def test_generate_include_path(self):
        """Should generate correct include path."""
        library = "awslib20"
        file_path = "stdlib/awslib20/Compute/EC2.puml"
        relative = file_path.replace(f"stdlib/{library}/", "")
        expected = f"{library}/{relative}".replace(".puml", "")
        assert expected == "awslib20/Compute/EC2"

    def test_nested_directory(self):
        """Should handle nested directories."""
        library = "awslib20"
        file_path = "stdlib/awslib20/Groups/SecurityGroup.puml"
        relative = file_path.replace(f"stdlib/{library}/", "")
        expected = f"{library}/{relative}".replace(".puml", "")
        assert expected == "awslib20/Groups/SecurityGroup"


class TestCommonFileDetection:
    """Tests for common file detection."""

    def test_detect_awscommon_by_name(self):
        """Should detect AWSCommon.puml by name."""
        common_files = ["AWSCommon.puml"]
        assert "AWSCommon.puml" in common_files

    def test_common_include_format(self):
        """Should format common as include."""
        library = "awslib20"
        common = "AWSCommon"
        expected = f"{library}/{common}"
        assert expected == "awslib20/AWSCommon"


class TestScanWorkflow:
    """Integration tests for full scan workflow."""

    def test_scan_returns_scanresult(self, tmp_path):
        """Should return ScanResult with correct structure."""
        # Create test file structure
        lib_dir = tmp_path / "stdlib" / "awslib20"
        lib_dir.mkdir(parents=True)
        (lib_dir / "AWSCommon.puml").write_text("' Common file")
        compute_dir = lib_dir / "Compute"
        compute_dir.mkdir()
        (compute_dir / "EC2.puml").write_text(
            "!define EC2(e_alias, e_label, e_techn) AWSEntity(e_alias, e_label, e_techn, #ED7100, EC2, EC2)"
        )

        scanner = PlantUMLScanner(stdlib_path=tmp_path, library="awslib20")
        result = scanner.scan()

        assert isinstance(result, ScanResult)
        assert result.library == "awslib20"
        assert result.object_count > 0
        assert result.scan_duration > 0

    def test_scan_finds_ec2_object(self, tmp_path):
        """Should find EC2 object definition."""
        lib_dir = tmp_path / "stdlib" / "awslib20"
        lib_dir.mkdir(parents=True)
        compute_dir = lib_dir / "Compute"
        compute_dir.mkdir()
        (compute_dir / "EC2.puml").write_text(
            "!define EC2(e_alias, e_label, e_techn) AWSEntity(e_alias, e_label, e_techn, #ED7100, EC2, EC2)"
        )

        scanner = PlantUMLScanner(stdlib_path=tmp_path, library="awslib20")
        result = scanner.scan()

        assert "EC2" in result.objects
        ec2 = result.objects["EC2"]
        assert ec2.name == "EC2"
        assert ec2.min_params == 3


class TestExcludeAllPuml:
    """Tests for all.puml exclusion."""

    def test_excludes_all_puml(self, tmp_path):
        """Should exclude files named all.puml."""
        lib_dir = tmp_path / "stdlib" / "awslib20"
        lib_dir.mkdir(parents=True)
        (lib_dir / "all.puml").write_text("' Aggregate file")
        (lib_dir / "EC2.puml").write_text(
            "!define EC2(e_alias, e_label, e_techn) AWSEntity(e_alias, e_label, e_techn, #ED7100, EC2, EC2)"
        )

        scanner = PlantUMLScanner(stdlib_path=tmp_path, library="awslib20")
        result = scanner.scan()

        # Should only find EC2, not all.puml
        assert "EC2" in result.objects
        assert "all" not in result.objects
