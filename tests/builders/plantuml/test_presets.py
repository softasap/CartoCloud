"""
Unit tests for link presets.
"""

import pytest

from cartocloud.builders.plantuml.presets import (
    ASSOCIATION,
    DEPENDENCY,
    DATA_FLOW,
)
from cartocloud.builders.plantuml.links import Link


class TestAssociationPreset:
    """Tests for ASSOCIATION preset."""

    def test_association_preset_exists(self):
        """ASSOCIATION preset should be available."""
        assert ASSOCIATION is not None

    def test_association_renders_as_solid_line(self):
        """ASSOCIATION should render as solid line with no arrow."""
        link = Link(source="A", target="B", spec=ASSOCIATION)
        result = link.render()
        assert result == "A -- B"


class TestDependencyPreset:
    """Tests for DEPENDENCY preset."""

    def test_dependency_preset_exists(self):
        """DEPENDENCY preset should be available."""
        assert DEPENDENCY is not None

    def test_dependency_renders_as_dashed_arrow(self):
        """DEPENDENCY should render as dashed line with arrow."""
        link = Link(source="A", target="B", spec=DEPENDENCY)
        result = link.render()
        assert result == "A ..> B"


class TestDataFlowPreset:
    """Tests for DATA_FLOW preset."""

    def test_data_flow_preset_exists(self):
        """DATA_FLOW preset should be available."""
        assert DATA_FLOW is not None

    def test_data_flow_renders_as_solid_arrow(self):
        """DATA_FLOW should render as solid line with arrow."""
        link = Link(source="A", target="B", spec=DATA_FLOW)
        result = link.render()
        assert result == "A --> B"


class TestPresetCustomization:
    """Tests for customizing presets."""

    def test_customize_preset_with_replace(self):
        """Should be able to customize preset using dataclasses.replace."""
        from dataclasses import replace

        custom = replace(DEPENDENCY, label="uses")
        assert custom.label == "uses"
        assert custom.line_kind == "dashed"  # original value preserved
