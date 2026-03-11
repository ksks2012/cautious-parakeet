#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for Stage 4: Data Editing Tool functionality.

Covers:
  - Validation (validate_item, validate_item_id, parse helpers)
  - delete_item_yaml (recycle + permanent delete)
  - New item creation logic (blank + copy)
  - Property editing (color, tags, shape, component add/delete)
  - Pre-save validation integration
"""

import os
import textwrap
import pytest
from pathlib import Path

import yaml

from backpack_editor.item import Item
from backpack_editor.component import (
    DamageComponent,
    HealComponent,
    TriggerComponent,
    BuffComponent,
    component_from_dict,
    bind_behavior,
)
from backpack_editor.item_loader import (
    ItemTemplate,
    load_item_template,
    save_item_yaml,
    item_yaml_path_for_id,
    delete_item_yaml,
    ItemDefinitionError,
)
from backpack_editor.validation import (
    ValidationResult,
    ValidationError,
    validate_item,
    validate_item_id,
    parse_color_string,
    parse_tags_string,
    parse_shape_string,
)


# =================================================================
#  parse_color_string
# =================================================================

class TestParseColorString:
    def test_comma_separated(self):
        assert parse_color_string("255, 128, 0") == (255, 128, 0)

    def test_space_separated(self):
        assert parse_color_string("255 128 0") == (255, 128, 0)

    def test_with_brackets(self):
        assert parse_color_string("[255, 128, 0]") == (255, 128, 0)

    def test_with_parens(self):
        assert parse_color_string("(255, 128, 0)") == (255, 128, 0)

    def test_zero_values(self):
        assert parse_color_string("0, 0, 0") == (0, 0, 0)

    def test_max_values(self):
        assert parse_color_string("255, 255, 255") == (255, 255, 255)

    def test_out_of_range(self):
        assert parse_color_string("256, 0, 0") is None

    def test_negative(self):
        assert parse_color_string("-1, 0, 0") is None

    def test_too_few(self):
        assert parse_color_string("255, 128") is None

    def test_too_many(self):
        assert parse_color_string("255, 128, 0, 100") is None

    def test_non_numeric(self):
        assert parse_color_string("red, green, blue") is None

    def test_empty(self):
        assert parse_color_string("") is None

    def test_whitespace(self):
        assert parse_color_string("  100 ,  200 ,  50  ") == (100, 200, 50)


# =================================================================
#  parse_tags_string
# =================================================================

class TestParseTagsString:
    def test_basic(self):
        assert parse_tags_string("weapon, metal") == {"weapon", "metal"}

    def test_single(self):
        assert parse_tags_string("armor") == {"armor"}

    def test_empty(self):
        assert parse_tags_string("") == set()

    def test_whitespace_trimmed(self):
        assert parse_tags_string("  weapon , metal  , magic  ") == {
            "weapon", "metal", "magic"
        }

    def test_trailing_comma(self):
        assert parse_tags_string("weapon, metal,") == {"weapon", "metal"}

    def test_duplicates_removed(self):
        result = parse_tags_string("weapon, weapon, metal")
        assert result == {"weapon", "metal"}


# =================================================================
#  parse_shape_string
# =================================================================

class TestParseShapeString:
    def test_space_separated_pairs(self):
        result = parse_shape_string("0,0  1,0  2,0  2,1")
        assert result == [(0, 0), (1, 0), (2, 0), (2, 1)]

    def test_single_cell(self):
        result = parse_shape_string("0,0")
        assert result == [(0, 0)]

    def test_with_brackets(self):
        result = parse_shape_string("[0,0] [1,0] [2,0]")
        assert result == [(0, 0), (1, 0), (2, 0)]

    def test_semicolon_separated(self):
        result = parse_shape_string("0,0;1,0;2,0")
        assert result == [(0, 0), (1, 0), (2, 0)]

    def test_empty(self):
        assert parse_shape_string("") is None

    def test_invalid_format(self):
        assert parse_shape_string("not a shape") is None

    def test_missing_col(self):
        assert parse_shape_string("0,0 1") is None


# =================================================================
#  validate_item
# =================================================================

class TestValidateItem:
    def test_valid_item(self):
        item = Item(name="Sword", offsets=[(0, 0), (1, 0)], color=(200, 50, 50))
        result = validate_item(item)
        assert result.ok

    def test_empty_name(self):
        item = Item(name="AB", offsets=[(0, 0)], color=(0, 0, 0))
        item.name = ""
        result = validate_item(item)
        assert not result.ok
        assert any("Name" in str(e) for e in result.errors)

    def test_short_name(self):
        item = Item(name="AB", offsets=[(0, 0)], color=(0, 0, 0))
        item.name = "X"
        result = validate_item(item)
        assert not result.ok
        assert any("at least 2" in str(e) for e in result.errors)

    def test_duplicate_name(self):
        item = Item(name="Sword", offsets=[(0, 0)], color=(200, 50, 50))
        result = validate_item(
            item, existing_names=["Sword", "Shield"]
        )
        assert not result.ok
        assert any("already in use" in str(e) for e in result.errors)

    def test_duplicate_name_case_insensitive(self):
        item = Item(name="sword", offsets=[(0, 0)], color=(200, 50, 50))
        result = validate_item(
            item, existing_names=["Sword", "Shield"]
        )
        assert not result.ok

    def test_same_name_as_original_is_ok(self):
        item = Item(name="Sword", offsets=[(0, 0)], color=(200, 50, 50))
        result = validate_item(
            item,
            existing_names=["Sword", "Shield"],
            original_name="Sword",
        )
        assert result.ok

    def test_bad_color(self):
        item = Item(name="Test", offsets=[(0, 0)], color=(200, 50, 50))
        item.color = (300, 0, 0)  # type: ignore[assignment]
        result = validate_item(item)
        assert not result.ok
        assert any("Color" in str(e) for e in result.errors)

    def test_empty_shape(self):
        item = Item(name="Test", offsets=[(0, 0)], color=(0, 0, 0))
        item._base_offsets = []
        result = validate_item(item)
        assert not result.ok
        assert any("Shape" in str(e) or "shape" in str(e) for e in result.errors)

    def test_valid_with_components(self):
        item = Item(
            name="Axe",
            offsets=[(0, 0), (1, 0)],
            color=(200, 100, 50),
            components=[DamageComponent(amount=5)],
        )
        result = validate_item(item)
        assert result.ok


# =================================================================
#  validate_item_id
# =================================================================

class TestValidateItemId:
    def test_valid_id(self):
        assert validate_item_id("iron_sword").ok

    def test_empty_id(self):
        assert not validate_item_id("").ok

    def test_starts_with_number(self):
        assert not validate_item_id("1sword").ok

    def test_uppercase(self):
        assert not validate_item_id("Iron_Sword").ok

    def test_with_dash(self):
        assert not validate_item_id("iron-sword").ok

    def test_single_letter(self):
        assert validate_item_id("x").ok


# =================================================================
#  ValidationResult
# =================================================================

class TestValidationResult:
    def test_empty_is_ok(self):
        r = ValidationResult()
        assert r.ok
        assert r.first_message() == ""

    def test_with_error(self):
        r = ValidationResult()
        r.add("name", "too short")
        assert not r.ok
        assert "name" in r.first_message()

    def test_all_messages(self):
        r = ValidationResult()
        r.add("name", "too short")
        r.add("color", "invalid")
        msg = r.all_messages()
        assert "name" in msg
        assert "color" in msg

    def test_validation_error_str(self):
        e = ValidationError("shape", "must contain anchor")
        assert str(e) == "[shape] must contain anchor"


# =================================================================
#  delete_item_yaml – recycle mode
# =================================================================

class TestDeleteItemYamlRecycle:
    def test_recycle_moves_to_trash(self, tmp_path: Path):
        d = tmp_path / "items"
        d.mkdir()
        f = d / "sword.yaml"
        f.write_text("id: sword\nshape: [[0,0]]\ncolor: [0,0,0]\n")

        result = delete_item_yaml("sword", directory=d, recycle=True)
        assert result == f
        assert not f.exists()
        assert (d / "_trash" / "sword.yaml").exists()

    def test_recycle_creates_trash_dir(self, tmp_path: Path):
        d = tmp_path / "items"
        d.mkdir()
        f = d / "axe.yaml"
        f.write_text("id: axe\nshape: [[0,0]]\ncolor: [0,0,0]\n")

        delete_item_yaml("axe", directory=d, recycle=True)
        assert (d / "_trash").is_dir()

    def test_recycle_overwrites_existing_trash(self, tmp_path: Path):
        d = tmp_path / "items"
        d.mkdir()
        trash = d / "_trash"
        trash.mkdir()

        f = d / "gem.yaml"
        f.write_text("id: gem\nshape: [[0,0]]\ncolor: [0,0,0]\nversion: 2\n")
        (trash / "gem.yaml").write_text("id: gem\nversion: 1\n")

        delete_item_yaml("gem", directory=d, recycle=True)
        # New version should be in trash
        with open(trash / "gem.yaml") as fh:
            data = yaml.safe_load(fh)
        assert data.get("version") == 2

    def test_returns_none_if_no_file(self, tmp_path: Path):
        d = tmp_path / "items"
        d.mkdir()
        result = delete_item_yaml("nonexistent", directory=d, recycle=True)
        assert result is None


# =================================================================
#  delete_item_yaml – permanent delete
# =================================================================

class TestDeleteItemYamlPermanent:
    def test_permanent_delete(self, tmp_path: Path):
        d = tmp_path / "items"
        d.mkdir()
        f = d / "shield.yaml"
        f.write_text("id: shield\nshape: [[0,0]]\ncolor: [0,0,0]\n")

        result = delete_item_yaml("shield", directory=d, recycle=False)
        assert result == f
        assert not f.exists()
        # No trash directory should be created
        assert not (d / "_trash").exists()


# =================================================================
#  New item (blank)
# =================================================================

class TestNewItemBlank:
    """Test creating a blank item programmatically."""

    def test_blank_item_has_single_cell(self):
        item = Item(name="New Item", offsets=[(0, 0)], color=(180, 180, 180))
        assert item.cell_count() == 1
        assert item.name == "New Item"
        assert item.color == (180, 180, 180)

    def test_blank_item_validates(self):
        item = Item(name="New Item", offsets=[(0, 0)], color=(180, 180, 180))
        result = validate_item(item)
        assert result.ok

    def test_blank_item_auto_save(self, tmp_path: Path):
        """Creating a blank item should auto-save a valid YAML file."""
        item = Item(name="New Item", offsets=[(0, 0)], color=(180, 180, 180))
        tmpl_id = "new_item"
        out = tmp_path / f"{tmpl_id}.yaml"
        save_item_yaml(item, out, item_id=tmpl_id)

        assert out.exists()
        tmpl = load_item_template(out)
        assert tmpl.name == "New Item"
        assert tmpl.shape == [(0, 0)]
        assert tmpl.color == (180, 180, 180)

    def test_blank_item_auto_save_unique_name(self, tmp_path: Path):
        """Multiple blank items get unique names and distinct YAML files."""
        existing = set()
        for i in range(3):
            base = "New Item"
            name = base
            counter = 2
            while name in existing:
                name = f"{base} {counter}"
                counter += 1
            existing.add(name)

            item = Item(name=name, offsets=[(0, 0)], color=(180, 180, 180))
            slug = name.lower().replace(" ", "_")
            out = tmp_path / f"{slug}.yaml"
            save_item_yaml(item, out, item_id=slug)

        files = list(tmp_path.glob("*.yaml"))
        assert len(files) == 3
        names = set()
        for f in files:
            tmpl = load_item_template(f)
            names.add(tmpl.name)
        assert names == {"New Item", "New Item 2", "New Item 3"}


# =================================================================
#  New item (copy)
# =================================================================

class TestNewItemCopy:
    """Test creating a copy of an existing item."""

    def test_copy_preserves_shape(self):
        src = Item(
            name="Sword",
            offsets=[(0, 0), (1, 0), (2, 0)],
            color=(200, 50, 50),
            tags={"weapon"},
            components=[DamageComponent(amount=5)],
        )
        comps = [component_from_dict(c.to_dict()) for c in src.components]
        copy = Item(
            name=f"{src.name} (Copy)",
            offsets=list(src._base_offsets),
            color=src.color,
            components=comps,
            tags=set(src.tags),
        )
        assert copy._base_offsets == src._base_offsets
        assert copy.color == src.color
        assert copy.tags == src.tags
        assert len(copy.components) == 1
        assert isinstance(copy.components[0], DamageComponent)

    def test_copy_has_independent_components(self):
        src = Item(
            name="Sword",
            offsets=[(0, 0)],
            color=(200, 50, 50),
            components=[DamageComponent(amount=5)],
        )
        comps = [component_from_dict(c.to_dict()) for c in src.components]
        copy = Item(
            name=f"{src.name} (Copy)",
            offsets=list(src._base_offsets),
            color=src.color,
            components=comps,
        )
        # Modify copy's component — should not affect source
        copy.components[0].amount = 99
        assert src.components[0].amount == 5

    def test_copy_validates(self):
        src = Item(
            name="Shield",
            offsets=[(0, 0), (0, 1), (1, 0), (1, 1)],
            color=(50, 50, 200),
            tags={"armor"},
        )
        copy = Item(
            name=f"{src.name} (Copy)",
            offsets=list(src._base_offsets),
            color=src.color,
            tags=set(src.tags),
        )
        result = validate_item(copy)
        assert result.ok

    def test_copy_auto_save(self, tmp_path: Path):
        """Copying an item should auto-save a valid YAML with all properties."""
        src = Item(
            name="Sword",
            offsets=[(0, 0), (1, 0), (2, 0)],
            color=(200, 50, 50),
            tags={"weapon"},
            components=[DamageComponent(amount=5)],
        )
        # Simulate the copy logic from the editor
        comps = [component_from_dict(c.to_dict()) for c in src.components]
        copy = Item(
            name=f"{src.name} (Copy)",
            offsets=list(src._base_offsets),
            color=src.color,
            components=comps,
            tags=set(src.tags),
        )
        tmpl_id = "sword__copy_"
        out = tmp_path / f"{tmpl_id}.yaml"
        save_item_yaml(copy, out, item_id=tmpl_id)

        assert out.exists()
        tmpl = load_item_template(out)
        assert tmpl.name == "Sword (Copy)"
        assert tmpl.shape == [(0, 0), (1, 0), (2, 0)]
        assert tmpl.color == (200, 50, 50)
        assert "weapon" in tmpl.tags
        assert len(tmpl.component_defs) == 1
        assert tmpl.component_defs[0]["type"] == "damage"

    def test_copy_auto_save_round_trip(self, tmp_path: Path):
        """Auto-saved copy can be loaded back and creates a valid item."""
        src = Item(
            name="Shield",
            offsets=[(0, 0), (0, 1), (1, 0), (1, 1)],
            color=(50, 50, 200),
            tags={"armor", "metal"},
            components=[HealComponent(amount=3), BuffComponent(stat="defense", value=1)],
        )
        comps = [component_from_dict(c.to_dict()) for c in src.components]
        copy = Item(
            name=f"{src.name} (Copy)",
            offsets=list(src._base_offsets),
            color=src.color,
            components=comps,
            tags=set(src.tags),
        )
        tmpl_id = "shield__copy_"
        out = tmp_path / f"{tmpl_id}.yaml"
        save_item_yaml(copy, out, item_id=tmpl_id)

        # Load back and create an item from the template
        tmpl = load_item_template(out)
        restored = tmpl.create()
        assert restored.name == "Shield (Copy)"
        assert restored.color == (50, 50, 200)
        assert restored.tags == {"armor", "metal"}
        assert len(restored.components) == 2
        result = validate_item(restored)
        assert result.ok


# =================================================================
#  Property editing
# =================================================================

class TestPropertyEditing:
    """Test programmatic editing of item properties."""

    def test_edit_color(self):
        item = Item(name="Test", offsets=[(0, 0)], color=(100, 100, 100))
        new_color = parse_color_string("200, 50, 50")
        assert new_color is not None
        item.color = new_color
        assert item.color == (200, 50, 50)

    def test_edit_tags(self):
        item = Item(name="Test", offsets=[(0, 0)], color=(0, 0, 0))
        new_tags = parse_tags_string("weapon, metal, sharp")
        item.tags = new_tags
        assert item.tags == {"weapon", "metal", "sharp"}

    def test_edit_shape(self):
        item = Item(name="Test", offsets=[(0, 0)], color=(0, 0, 0))
        new_shape = parse_shape_string("0,0  1,0  2,0")
        assert new_shape is not None
        item._base_offsets = sorted(set(new_shape))
        item._rotated_cache = {0: list(item._base_offsets)}
        assert item._base_offsets == [(0, 0), (1, 0), (2, 0)]

    def test_add_component(self):
        item = Item(name="Test", offsets=[(0, 0)], color=(0, 0, 0))
        assert len(item.components) == 0
        item.components.append(DamageComponent(amount=3))
        assert len(item.components) == 1

    def test_delete_component(self):
        item = Item(
            name="Test",
            offsets=[(0, 0)],
            color=(0, 0, 0),
            components=[DamageComponent(amount=3), HealComponent(amount=2)],
        )
        removed = item.components.pop(0)
        assert isinstance(removed, DamageComponent)
        assert len(item.components) == 1
        assert isinstance(item.components[0], HealComponent)


# =================================================================
#  Pre-save validation integration
# =================================================================

class TestPreSaveValidation:
    """Validation should catch issues before YAML write."""

    def test_valid_item_passes(self):
        item = Item(
            name="Crystal",
            offsets=[(0, 0), (1, 0)],
            color=(150, 80, 220),
            tags={"magic"},
        )
        result = validate_item(item, existing_names=["Sword", "Shield"])
        assert result.ok

    def test_missing_anchor_fails(self):
        item = Item(name="Test", offsets=[(0, 0)], color=(0, 0, 0))
        item._base_offsets = [(1, 1)]  # no anchor (0,0)
        result = validate_item(item)
        assert not result.ok
        assert any("anchor" in str(e) for e in result.errors)

    def test_duplicate_name_fails(self):
        item = Item(name="Sword", offsets=[(0, 0)], color=(0, 0, 0))
        result = validate_item(item, existing_names=["Sword"])
        assert not result.ok

    def test_rename_to_duplicate_fails(self):
        item = Item(name="Shield", offsets=[(0, 0)], color=(0, 0, 0))
        result = validate_item(
            item,
            existing_names=["Sword", "Shield"],
            original_name="Axe",  # this was the old name
        )
        assert not result.ok

    def test_save_after_edit_round_trip(self, tmp_path: Path):
        """Edit properties then save — should produce valid YAML."""
        item = Item(
            name="My Sword",
            offsets=[(0, 0), (1, 0)],
            color=(200, 50, 50),
            tags={"weapon"},
            components=[DamageComponent(amount=5)],
        )
        # Edit: change color, add tag, add component
        item.color = (255, 100, 0)
        item.tags.add("fire")
        item.components.append(BuffComponent(stat="attack", value=2))

        # Validate
        result = validate_item(item)
        assert result.ok

        # Save
        out = tmp_path / "my_sword.yaml"
        save_item_yaml(item, out, item_id="my_sword")

        # Load back and verify
        tmpl = load_item_template(out)
        restored = tmpl.create()
        assert restored.name == "My Sword"
        assert restored.color == (255, 100, 0)
        assert "fire" in restored.tags
        assert "weapon" in restored.tags
        assert len(restored.components) == 2
