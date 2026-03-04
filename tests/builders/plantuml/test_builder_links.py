"""
Integration tests for DiagramBuilder link functionality.
"""

import pytest

from cartocloud.builders.plantuml.builder import DiagramBuilder
from cartocloud.builders.plantuml.models import PlantUMLObject
from cartocloud.builders.plantuml.links import LinkSpec


class TestDiagramBuilderLinkWithObject:
    """Tests for DiagramBuilder.link() with PlantUMLObject instances."""

    def test_link_accepts_plantuml_object_instances(self):
        """Should accept PlantUMLObject instances for source and target."""
        builder = DiagramBuilder(title="Test")
        obj1 = PlantUMLObject(alias="obj1", label="Object 1")
        obj2 = PlantUMLObject(alias="obj2", label="Object 2")

        builder.add(obj1).add(obj2)
        result = builder.link(obj1, obj2, LinkSpec())

        assert result is builder  # returns self for chaining


class TestDiagramBuilderLinkWithAlias:
    """Tests for DiagramBuilder.link() with string aliases."""

    def test_link_accepts_string_aliases(self):
        """Should accept string aliases for source and target."""
        builder = DiagramBuilder(title="Test")
        obj1 = PlantUMLObject(alias="obj1", label="Object 1")
        obj2 = PlantUMLObject(alias="obj2", label="Object 2")

        builder.add(obj1).add(obj2)
        result = builder.link("obj1", "obj2", LinkSpec())

        assert result is builder


class TestDiagramBuilderLinkValidation:
    """Tests for DiagramBuilder.link() validation."""

    def test_link_with_string_alias_validates_immediately(self):
        """Should validate that string aliases exist immediately."""
        builder = DiagramBuilder(title="Test")
        builder.add(PlantUMLObject(alias="existing", label="Exists"))

        with pytest.raises(ValueError, match="not found"):
            builder.link("existing", "nonexistent", LinkSpec())

    def test_link_with_empty_string_raises_error(self):
        """Should raise ValueError for empty string."""
        builder = DiagramBuilder(title="Test")

        with pytest.raises(ValueError, match="empty"):
            builder.link("", "obj2", LinkSpec())


class TestDiagramBuilderFind:
    """Tests for DiagramBuilder.find() method."""

    def test_find_returns_object_for_existing_alias(self):
        """Should return the PlantUMLObject for an existing alias."""
        builder = DiagramBuilder(title="Test")
        obj = PlantUMLObject(alias="myobj", label="My Object")
        builder.add(obj)

        result = builder.find("myobj")

        assert result is obj

    def test_find_returns_none_for_nonexistent_alias(self):
        """Should return None for a non-existent alias."""
        builder = DiagramBuilder(title="Test")

        result = builder.find("nonexistent")

        assert result is None


class TestDiagramBuilderBuildValidation:
    """Tests for DiagramBuilder.build() link validation."""

    def test_build_validates_all_link_references(self):
        """Should validate that all link references exist at build time."""
        from cartocloud.builders.plantuml.links import Link

        builder = DiagramBuilder(title="Test")
        obj1 = PlantUMLObject(alias="obj1", label="Object 1")
        builder.add(obj1)

        # Manually add a link with non-existent target
        builder._links.append(Link(source="obj1", target="missing", spec=LinkSpec()))

        with pytest.raises(ValueError, match="missing"):
            builder.build()
