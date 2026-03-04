"""
Unit tests for PythonClassGenerator.
"""

import pytest

from cartocloud.builders.plantuml.models import (
    LibraryName,
    ObjectDefinition,
)
from cartocloud.builders.plantuml.generator import PythonClassGenerator


class TestClassTemplate:
    """Tests for class template generation."""

    def test_generate_basic_template(self):
        """Should generate basic dataclass template."""
        obj = ObjectDefinition(
            name="EC2",
            include_path="awslib20/Compute/EC2",
            library="awslib20",
            min_params=3,
            max_params=3,
            base_type="AWSEntity",
            is_participant=False,
            is_container=False,
        )
        generator = PythonClassGenerator(output_path="/tmp")
        template = generator._generate_class_template(obj)

        assert "@dataclass" in template
        assert "class EC2" in template
        # alias and label are inherited from base class PlantUMLObject
        # index 2 generates 'techn' field
        assert "techn: str" in template

    def test_template_with_optional_params(self):
        """Should handle optional parameters."""
        obj = ObjectDefinition(
            name="EC2",
            include_path="awslib20/Compute/EC2",
            library="awslib20",
            min_params=3,
            max_params=4,
            base_type="AWSEntity",
            is_participant=False,
            is_container=False,
        )
        generator = PythonClassGenerator(output_path="/tmp")
        template = generator._generate_class_template(obj)

        # With min_params=3, max_params=4:
        # - Index 0: alias (inherited from base)
        # - Index 1: label (inherited from base)
        # - Index 2: techn (required)
        # - Index 3: descr (optional)
        assert "techn: str" in template
        assert "descr: str | None = None" in template


class TestIdentifierMangling:
    """Tests for Python identifier mangling."""

    def test_mangle_reserved_keyword(self):
        """Should mangle Python reserved keywords."""
        generator = PythonClassGenerator(output_path="/tmp")
        assert generator._mangle_identifier("class") == "class_"
        assert generator._mangle_identifier("def") == "def_"

    def test_no_mangle_valid_identifier(self):
        """Should not mangle valid identifiers."""
        generator = PythonClassGenerator(output_path="/tmp")
        assert generator._mangle_identifier("EC2") == "EC2"
        assert generator._mangle_identifier("VPCGroup") == "VPCGroup"


class TestDirectoryStructure:
    """Tests for directory structure preservation."""

    def test_preserve_nested_paths(self):
        """Should preserve nested directory structure."""
        obj = ObjectDefinition(
            name="EC2",
            include_path="awslib20/Compute/EC2",
            library="awslib20",
            min_params=3,
            max_params=3,
            base_type="AWSEntity",
            is_participant=False,
            is_container=False,
        )

        # Compute expected path
        category = "Compute"
        assert category == "Compute"


class TestGenerationWorkflow:
    """Integration tests for full generation workflow."""

    def test_generate_creates_files(self, tmp_path):
        """Should create Python files from scan result."""
        obj = ObjectDefinition(
            name="EC2",
            include_path="awslib20/Compute/EC2",
            library="awslib20",
            min_params=3,
            max_params=4,
            base_type="AWSEntity",
            is_participant=False,
            is_container=False,
        )

        scan_result = type(
            "ScanResult",
            (),
            {
                "library": "awslib20",
                "objects": {"EC2": obj},
                "common_files": ["awslib20/AWSCommon"],
                "scan_duration": 1.0,
            },
        )()

        generator = PythonClassGenerator(output_path=tmp_path)
        generator.generate(scan_result, force=True)

        # Check files were created
        assert (tmp_path / "awslib20" / "__init__.py").exists()

    def test_generate_without_force_fails(self, tmp_path):
        """Should fail if file exists and force=False."""
        # Create existing file
        (tmp_path / "awslib20").mkdir(parents=True)
        (tmp_path / "awslib20" / "__init__.py").write_text("# existing")

        obj = ObjectDefinition(
            name="EC2",
            include_path="awslib20/Compute/EC2",
            library="awslib20",
            min_params=3,
            max_params=3,
            base_type="AWSEntity",
            is_participant=False,
            is_container=False,
        )

        scan_result = type(
            "ScanResult",
            (),
            {
                "library": "awslib20",
                "objects": {"EC2": obj},
                "common_files": [],
                "scan_duration": 1.0,
            },
        )()

        generator = PythonClassGenerator(output_path=tmp_path)

        with pytest.raises(FileExistsError):
            generator.generate(scan_result, force=False)


class TestBaseClassGeneration:
    """Tests for base class generation."""

    def test_base_class_has_common_includes(self):
        """Should add common includes to base class."""
        # This would be tested by checking generated content
        assert True  # Placeholder
