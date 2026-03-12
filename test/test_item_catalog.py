#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for ItemCatalog — pure-logic item management layer.

All tests are independent of pygame / UI.
"""

import textwrap
import pytest
from pathlib import Path

import yaml

from backpack_editor.item import Item
from backpack_editor.item_catalog import ItemCatalog, CatalogResult
from backpack_editor.item_loader import (
    load_item_template,
    save_item_yaml,
)
import backpack_editor.item_loader as _loader_mod
from backpack_editor.component import (
    DamageComponent,
    HealComponent,
    BuffComponent,
    component_from_dict,
)
from backpack_editor.validation import validate_item


# Reset the global item registry after each test so that monkeypatched
# _default_data_dir values do not leak into subsequent tests.
@pytest.fixture(autouse=True)
def _reset_global_registry():
    yield
    _loader_mod._item_registry = None


# =====================================================================
#  Helpers
# =====================================================================

def _write_yaml(path: Path, data: dict) -> None:
    """Write a YAML file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as fh:
        yaml.dump(data, fh, sort_keys=False)


def _make_item_yaml(directory: Path, item_id: str, name: str, **kw) -> Path:
    """Create a minimal valid item YAML file."""
    data = {
        "id": item_id,
        "name": name,
        "shape": kw.get("shape", [[0, 0]]),
        "color": kw.get("color", [100, 100, 100]),
    }
    if "tags" in kw:
        data["tags"] = kw["tags"]
    if "components" in kw:
        data["components"] = kw["components"]
    path = directory / f"{item_id}.yaml"
    _write_yaml(path, data)
    return path


# =====================================================================
#  CatalogResult
# =====================================================================

class TestCatalogResult:
    def test_ok_result(self):
        r = CatalogResult(ok=True, message="done")
        assert r.ok
        assert r.message == "done"
        assert r.item is None
        assert r.template_id is None

    def test_error_result(self):
        r = CatalogResult(ok=False, message="oops")
        assert not r.ok
        assert r.message == "oops"

    def test_result_with_item(self):
        item = Item(name="Test", offsets=[(0, 0)], color=(0, 0, 0))
        r = CatalogResult(ok=True, message="ok", item=item, template_id="test")
        assert r.item is item
        assert r.template_id == "test"


# =====================================================================
#  Load / Reload
# =====================================================================

class TestCatalogLoad:
    def test_load_populates_templates(self):
        catalog = ItemCatalog()
        catalog.load_all()
        # Default data/items/ directory has 4 items
        assert catalog.template_count >= 4

    def test_load_errors_empty_on_success(self):
        catalog = ItemCatalog()
        catalog.load_all()
        assert catalog.error_count == 0

    def test_reload_is_alias(self):
        catalog = ItemCatalog()
        catalog.reload()
        assert catalog.template_count >= 4


# =====================================================================
#  Template queries
# =====================================================================

class TestTemplateQueries:
    def test_get_template_existing(self):
        catalog = ItemCatalog()
        catalog.load_all()
        # l_shape is one of the default items
        tmpl = catalog.get_template("l_shape")
        assert tmpl is not None
        assert tmpl.name == "L-Shape"

    def test_get_template_missing(self):
        catalog = ItemCatalog()
        catalog.load_all()
        assert catalog.get_template("nonexistent_xyz") is None

    def test_resolve_template_id_known(self):
        catalog = ItemCatalog()
        catalog.load_all()
        # Create an item with the same name as a known template
        item = Item(name="L-Shape", offsets=[(0, 0)], color=(0, 0, 0))
        assert catalog.resolve_template_id(item) == "l_shape"

    def test_resolve_template_id_unknown_slugifies(self):
        catalog = ItemCatalog()
        catalog.load_all()
        item = Item(name="My Cool Weapon", offsets=[(0, 0)], color=(0, 0, 0))
        assert catalog.resolve_template_id(item) == "my_cool_weapon"

    def test_resolve_template_id_with_dash(self):
        catalog = ItemCatalog()
        item = Item(name="fire-sword", offsets=[(0, 0)], color=(0, 0, 0))
        assert catalog.resolve_template_id(item) == "fire_sword"

    def test_existing_names(self):
        catalog = ItemCatalog()
        catalog.load_all()
        names = catalog.existing_names()
        assert "L-Shape" in names
        assert isinstance(names, set)

    def test_templates_returns_copy(self):
        catalog = ItemCatalog()
        catalog.load_all()
        t1 = catalog.templates
        t2 = catalog.templates
        assert t1 == t2
        assert t1 is not t2  # distinct dicts


# =====================================================================
#  Create blank
# =====================================================================

class TestCreateBlank:
    def test_blank_returns_ok(self, tmp_path: Path, monkeypatch):
        """Create blank with isolated data directory."""
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        catalog = ItemCatalog()
        catalog.load_all()
        result = catalog.create_blank()
        assert result.ok
        assert result.item is not None
        assert result.item.name == "New Item"
        assert result.template_id == "new_item"

    def test_blank_saves_yaml(self, tmp_path: Path, monkeypatch):
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        catalog = ItemCatalog()
        catalog.load_all()
        result = catalog.create_blank()
        assert result.ok
        # The YAML file should exist
        yaml_files = list(items_dir.glob("*.yaml"))
        assert len(yaml_files) == 1
        tmpl = load_item_template(yaml_files[0])
        assert tmpl.name == "New Item"

    def test_blank_unique_names(self, tmp_path: Path, monkeypatch):
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        catalog = ItemCatalog()
        catalog.load_all()

        r1 = catalog.create_blank()
        r2 = catalog.create_blank()
        r3 = catalog.create_blank()
        assert r1.ok and r2.ok and r3.ok
        names = {r1.item.name, r2.item.name, r3.item.name}
        assert names == {"New Item", "New Item 2", "New Item 3"}

    def test_blank_reloads_registry(self, tmp_path: Path, monkeypatch):
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        catalog = ItemCatalog()
        catalog.load_all()
        assert catalog.template_count == 0
        catalog.create_blank()
        assert catalog.template_count == 1


# =====================================================================
#  Create copy
# =====================================================================

class TestCreateCopy:
    def test_copy_returns_ok(self, tmp_path: Path, monkeypatch):
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        src = Item(
            name="Sword",
            offsets=[(0, 0), (1, 0), (2, 0)],
            color=(200, 50, 50),
            tags={"weapon"},
            components=[DamageComponent(amount=5)],
        )
        # Save the source first
        save_item_yaml(src, items_dir / "sword.yaml", item_id="sword")

        catalog = ItemCatalog()
        catalog.load_all()
        result = catalog.create_copy(src)
        assert result.ok
        assert result.item is not None
        assert result.item.name == "Sword (Copy)"

    def test_copy_preserves_properties(self, tmp_path: Path, monkeypatch):
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        src = Item(
            name="Shield",
            offsets=[(0, 0), (0, 1), (1, 0), (1, 1)],
            color=(50, 50, 200),
            tags={"armor", "metal"},
            components=[HealComponent(amount=3)],
        )
        save_item_yaml(src, items_dir / "shield.yaml", item_id="shield")

        catalog = ItemCatalog()
        catalog.load_all()
        result = catalog.create_copy(src)
        assert result.ok
        copy = result.item
        assert copy.color == src.color
        assert copy.tags == src.tags
        assert copy._base_offsets == src._base_offsets
        assert len(copy.components) == 1

    def test_copy_has_independent_components(self, tmp_path: Path, monkeypatch):
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        src = Item(
            name="Axe",
            offsets=[(0, 0)],
            color=(100, 100, 100),
            components=[DamageComponent(amount=7)],
        )
        save_item_yaml(src, items_dir / "axe.yaml", item_id="axe")

        catalog = ItemCatalog()
        catalog.load_all()
        result = catalog.create_copy(src)
        result.item.components[0].amount = 99
        assert src.components[0].amount == 7  # unaffected

    def test_copy_unique_names_with_extra(self, tmp_path: Path, monkeypatch):
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        src = Item(name="Bow", offsets=[(0, 0)], color=(0, 0, 0))
        save_item_yaml(src, items_dir / "bow.yaml", item_id="bow")

        catalog = ItemCatalog()
        catalog.load_all()

        r1 = catalog.create_copy(src)
        # Second copy — "Bow (Copy)" already exists as a template now
        r2 = catalog.create_copy(src)
        assert r1.item.name == "Bow (Copy)"
        assert r2.item.name == "Bow (Copy 2)"

    def test_copy_saves_yaml_round_trip(self, tmp_path: Path, monkeypatch):
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        src = Item(
            name="Staff",
            offsets=[(0, 0), (1, 0)],
            color=(100, 50, 200),
            tags={"magic"},
            components=[BuffComponent(stat="attack", value=2)],
        )
        save_item_yaml(src, items_dir / "staff.yaml", item_id="staff")

        catalog = ItemCatalog()
        catalog.load_all()
        result = catalog.create_copy(src)
        assert result.ok

        # Load the copy's YAML and verify round-trip
        tmpl = catalog.get_template(result.template_id)
        assert tmpl is not None
        restored = tmpl.create()
        assert restored.name == "Staff (Copy)"
        assert restored.color == (100, 50, 200)
        assert "magic" in restored.tags
        assert len(restored.components) == 1


# =====================================================================
#  Delete
# =====================================================================

class TestDelete:
    def test_delete_recycles(self, tmp_path: Path, monkeypatch):
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        _make_item_yaml(items_dir, "sword", "Sword")
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        catalog = ItemCatalog()
        catalog.load_all()
        assert catalog.template_count == 1

        result = catalog.delete("sword", recycle=True)
        assert result.ok
        assert "_trash" in result.message
        assert catalog.template_count == 0
        assert (items_dir / "_trash" / "sword.yaml").exists()

    def test_delete_permanent(self, tmp_path: Path, monkeypatch):
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        _make_item_yaml(items_dir, "shield", "Shield")
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        catalog = ItemCatalog()
        catalog.load_all()

        result = catalog.delete("shield", recycle=False)
        assert result.ok
        assert "deleted" in result.message
        assert not (items_dir / "shield.yaml").exists()
        assert not (items_dir / "_trash").exists()

    def test_delete_missing_file(self, tmp_path: Path, monkeypatch):
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        catalog = ItemCatalog()
        catalog.load_all()

        result = catalog.delete("nonexistent")
        assert result.ok  # not an error, just "nothing to delete"
        assert "No YAML" in result.message


# =====================================================================
#  Save (update existing item)
# =====================================================================

class TestSaveItem:
    def test_save_valid_item(self, tmp_path: Path, monkeypatch):
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        _make_item_yaml(items_dir, "sword", "Sword")
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        catalog = ItemCatalog()
        catalog.load_all()

        item = Item(
            name="Sword",
            offsets=[(0, 0), (1, 0)],
            color=(255, 0, 0),
        )
        result = catalog.save_item(item, original_name="Sword")
        assert result.ok
        assert "Saved YAML" in result.message

    def test_save_rejects_empty_name(self, tmp_path: Path, monkeypatch):
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        catalog = ItemCatalog()
        catalog.load_all()

        item = Item(name="", offsets=[(0, 0)], color=(0, 0, 0))
        # Force the name to empty (Item might strip it)
        item.name = ""
        result = catalog.save_item(item)
        assert not result.ok
        assert "Name" in result.message or "name" in result.message

    def test_save_rejects_duplicate_name(self, tmp_path: Path, monkeypatch):
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        _make_item_yaml(items_dir, "sword", "Sword")
        _make_item_yaml(items_dir, "shield", "Shield")
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        catalog = ItemCatalog()
        catalog.load_all()

        # Try to save a new item with an existing name
        item = Item(name="Sword", offsets=[(0, 0)], color=(0, 0, 0))
        result = catalog.save_item(item, original_name="New Thing")
        assert not result.ok
        assert "already in use" in result.message

    def test_save_preserves_description(self, tmp_path: Path, monkeypatch):
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        # Write a YAML with a description field
        data = {
            "id": "crystal",
            "name": "Crystal",
            "description": "A shiny gem",
            "shape": [[0, 0]],
            "color": [100, 200, 255],
        }
        _write_yaml(items_dir / "crystal.yaml", data)
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        catalog = ItemCatalog()
        catalog.load_all()

        item = Item(name="Crystal", offsets=[(0, 0)], color=(100, 200, 255))
        result = catalog.save_item(item, original_name="Crystal")
        assert result.ok

        # Re-read the YAML to check description is preserved
        with open(items_dir / "crystal.yaml") as fh:
            saved = yaml.safe_load(fh)
        assert saved["description"] == "A shiny gem"

    def test_save_reloads_registry(self, tmp_path: Path, monkeypatch):
        items_dir = tmp_path / "data" / "items"
        items_dir.mkdir(parents=True)
        _make_item_yaml(items_dir, "sword", "Sword")
        monkeypatch.setattr(
            "backpack_editor.item_loader._default_data_dir",
            lambda: items_dir,
        )
        catalog = ItemCatalog()
        catalog.load_all()

        item = Item(
            name="Sword",
            offsets=[(0, 0), (1, 0), (2, 0)],
            color=(255, 0, 0),
        )
        catalog.save_item(item, original_name="Sword")

        # Registry should now reflect the updated shape
        tmpl = catalog.get_template("sword")
        assert tmpl is not None
        assert tmpl.shape == [(0, 0), (1, 0), (2, 0)]
