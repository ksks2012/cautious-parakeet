#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for Stage 3: YAML write-back functionality.

Covers:
  - Item.to_yaml_dict() output format and content
  - Component.to_yaml_dict() with and without behavior binding
  - save_item_yaml() file I/O, atomic write safety
  - item_yaml_path_for_id() path resolution
  - Round-trip: save → load → compare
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
    bind_behavior,
    behavior_registry,
)
from backpack_editor.item_loader import (
    ItemTemplate,
    load_item_template,
    load_item_templates,
    save_item_yaml,
    item_yaml_path_for_id,
    _validate_and_parse,
    ItemDefinitionError,
)


# =================================================================
#  Helpers
# =================================================================

def _write_yaml(tmp_path: Path, filename: str, content: str) -> Path:
    p = tmp_path / filename
    p.write_text(textwrap.dedent(content), encoding="utf-8")
    return p


# =================================================================
#  Component.to_yaml_dict()
# =================================================================

class TestComponentToYamlDict:
    """Component.to_yaml_dict() should include behavior name if bound."""

    def test_damage_without_behavior(self):
        comp = DamageComponent(amount=5)
        d = comp.to_yaml_dict()
        assert d == {"type": "damage", "amount": 5}
        assert "behavior" not in d

    def test_heal_without_behavior(self):
        comp = HealComponent(amount=3)
        d = comp.to_yaml_dict()
        assert d == {"type": "heal", "amount": 3}
        assert "behavior" not in d

    def test_trigger_without_behavior(self):
        comp = TriggerComponent(event="on_adjacent", effect="none")
        d = comp.to_yaml_dict()
        assert d["type"] == "trigger"
        assert "behavior" not in d

    def test_buff_without_behavior(self):
        comp = BuffComponent(stat="armor", value=2)
        d = comp.to_yaml_dict()
        assert d == {"type": "buff", "stat": "armor", "value": 2}
        assert "behavior" not in d

    def test_damage_with_behavior(self):
        comp = DamageComponent(amount=7)
        bind_behavior(comp, "double_damage")
        d = comp.to_yaml_dict()
        assert d["type"] == "damage"
        assert d["amount"] == 7
        assert d["behavior"] == "double_damage"

    def test_trigger_with_behavior(self):
        comp = TriggerComponent(
            event="on_adjacent",
            effect="double_damage",
            required_tags={"weapon"},
        )
        bind_behavior(comp, "double_damage")
        d = comp.to_yaml_dict()
        assert d["behavior"] == "double_damage"
        assert d["required_tags"] == ["weapon"]

    def test_behavior_name_only_not_function(self):
        """The behavior field must be a string, not a callable."""
        comp = BuffComponent(stat="speed", value=1)
        bind_behavior(comp, "amplify_buff")
        d = comp.to_yaml_dict()
        assert isinstance(d["behavior"], str)
        assert d["behavior"] == "amplify_buff"


# =================================================================
#  Item.to_yaml_dict()
# =================================================================

class TestItemToYamlDict:
    """Item.to_yaml_dict() should output YAML-schema-compatible dict."""

    def test_minimal_item(self):
        item = Item(name="Dot", offsets=[(0, 0)], color=(255, 0, 0))
        d = item.to_yaml_dict()
        assert d["id"] == "dot"
        assert d["name"] == "Dot"
        assert d["shape"] == [[0, 0]]
        assert d["color"] == [255, 0, 0]
        # No tags or components → keys should be absent
        assert "tags" not in d
        assert "components" not in d

    def test_item_with_custom_id(self):
        item = Item(name="Iron Sword", offsets=[(0, 0), (1, 0)], color=(200, 50, 50))
        d = item.to_yaml_dict(item_id="iron_sword")
        assert d["id"] == "iron_sword"

    def test_item_with_tags(self):
        item = Item(
            name="Shield",
            offsets=[(0, 0), (0, 1), (1, 0), (1, 1)],
            color=(50, 50, 200),
            tags={"armor", "metal"},
        )
        d = item.to_yaml_dict()
        assert d["tags"] == ["armor", "metal"]  # sorted

    def test_item_with_components(self):
        item = Item(
            name="Axe",
            offsets=[(0, 0), (1, 0)],
            color=(200, 100, 50),
            components=[DamageComponent(amount=4)],
        )
        d = item.to_yaml_dict()
        assert len(d["components"]) == 1
        assert d["components"][0]["type"] == "damage"
        assert d["components"][0]["amount"] == 4

    def test_item_with_behavior_in_component(self):
        trig = TriggerComponent(
            event="on_adjacent",
            effect="double_damage",
            required_tags={"weapon"},
        )
        bind_behavior(trig, "double_damage")
        item = Item(
            name="Rune",
            offsets=[(0, 0)],
            color=(180, 80, 220),
            components=[trig],
            tags={"magic"},
        )
        d = item.to_yaml_dict()
        assert d["components"][0]["behavior"] == "double_damage"

    def test_id_derived_from_name(self):
        """When no item_id is given, slug is derived from name."""
        item = Item(name="L-Shape", offsets=[(0, 0)], color=(0, 0, 0))
        d = item.to_yaml_dict()
        assert d["id"] == "l_shape"

    def test_uses_base_offsets_not_rotated(self):
        """to_yaml_dict should output the base (unrotated) shape."""
        item = Item(
            name="Bar",
            offsets=[(0, 0), (1, 0), (2, 0)],
            color=(100, 100, 100),
        )
        item.rotate_cw()  # now horizontal
        d = item.to_yaml_dict()
        # shape should be the original vertical orientation
        assert [0, 0] in d["shape"]
        assert [1, 0] in d["shape"]
        assert [2, 0] in d["shape"]


# =================================================================
#  save_item_yaml()
# =================================================================

class TestSaveItemYaml:
    def test_save_creates_file(self, tmp_path: Path):
        item = Item(
            name="Test Sword",
            offsets=[(0, 0), (1, 0)],
            color=(200, 50, 50),
            tags={"weapon"},
            components=[DamageComponent(amount=3)],
        )
        out = tmp_path / "test_sword.yaml"
        result = save_item_yaml(item, out, item_id="test_sword")
        assert result.exists()
        assert result == out.resolve()

    def test_saved_content_is_valid_yaml(self, tmp_path: Path):
        item = Item(
            name="Shield",
            offsets=[(0, 0), (0, 1), (1, 0), (1, 1)],
            color=(50, 50, 200),
            tags={"armor"},
            components=[BuffComponent(stat="armor", value=5)],
        )
        out = tmp_path / "shield.yaml"
        save_item_yaml(item, out, item_id="shield")

        with open(out, "r") as f:
            data = yaml.safe_load(f)
        assert data["id"] == "shield"
        assert data["name"] == "Shield"
        assert len(data["shape"]) == 4
        assert data["color"] == [50, 50, 200]
        assert data["tags"] == ["armor"]
        assert data["components"][0]["type"] == "buff"

    def test_saved_content_passes_validation(self, tmp_path: Path):
        """The saved YAML should pass our own _validate_and_parse."""
        item = Item(
            name="Wand",
            offsets=[(0, 0), (1, 0), (2, 0)],
            color=(150, 80, 220),
            tags={"magic", "weapon"},
            components=[
                DamageComponent(amount=5),
                TriggerComponent(
                    event="on_adjacent",
                    effect="amplify",
                    required_tags={"magic"},
                ),
            ],
        )
        out = tmp_path / "wand.yaml"
        save_item_yaml(item, out, item_id="wand")

        tmpl = load_item_template(out)
        assert tmpl.id == "wand"
        assert tmpl.name == "Wand"
        assert len(tmpl.component_defs) == 2

    def test_save_with_description(self, tmp_path: Path):
        item = Item(name="Gem", offsets=[(0, 0)], color=(200, 50, 200))
        out = tmp_path / "gem.yaml"
        save_item_yaml(item, out, item_id="gem", description="A shiny gem.")

        with open(out, "r") as f:
            data = yaml.safe_load(f)
        assert data["description"] == "A shiny gem."

    def test_save_overwrites_existing(self, tmp_path: Path):
        item = Item(name="Sword", offsets=[(0, 0)], color=(200, 50, 50))
        out = tmp_path / "sword.yaml"

        # First save
        save_item_yaml(item, out, item_id="sword")
        with open(out, "r") as f:
            data1 = yaml.safe_load(f)
        assert data1["color"] == [200, 50, 50]

        # Modify and save again
        item.color = (100, 200, 100)
        save_item_yaml(item, out, item_id="sword")
        with open(out, "r") as f:
            data2 = yaml.safe_load(f)
        assert data2["color"] == [100, 200, 100]

    def test_save_creates_parent_directories(self, tmp_path: Path):
        item = Item(name="Dot", offsets=[(0, 0)], color=(0, 0, 0))
        out = tmp_path / "sub" / "dir" / "dot.yaml"
        result = save_item_yaml(item, out, item_id="dot")
        assert result.exists()

    def test_atomic_write_no_leftover_tmp(self, tmp_path: Path):
        """After a successful save, no .tmp files should remain."""
        item = Item(name="Dot", offsets=[(0, 0)], color=(0, 0, 0))
        out = tmp_path / "dot.yaml"
        save_item_yaml(item, out, item_id="dot")

        tmp_files = list(tmp_path.glob("*.tmp"))
        assert tmp_files == []

    def test_save_with_behavior(self, tmp_path: Path):
        """Behavior name should appear in the saved YAML."""
        trig = TriggerComponent(
            event="on_adjacent",
            effect="double_damage",
            required_tags={"weapon"},
        )
        bind_behavior(trig, "double_damage")
        item = Item(
            name="Rune",
            offsets=[(0, 0)],
            color=(180, 80, 220),
            components=[trig],
        )
        out = tmp_path / "rune.yaml"
        save_item_yaml(item, out, item_id="rune")

        with open(out, "r") as f:
            data = yaml.safe_load(f)
        assert data["components"][0]["behavior"] == "double_damage"


# =================================================================
#  Round-trip: save → load → compare
# =================================================================

class TestSaveLoadRoundTrip:
    def test_full_round_trip(self, tmp_path: Path):
        """Save an Item, load it back, compare all fields."""
        trig = TriggerComponent(
            event="on_adjacent",
            effect="amplify",
            required_tags={"magic"},
        )
        bind_behavior(trig, "double_damage")
        original = Item(
            name="Crystal Wand",
            offsets=[(0, 0), (1, 0), (2, 0)],
            color=(150, 80, 220),
            tags={"magic", "weapon"},
            components=[
                DamageComponent(amount=5),
                trig,
            ],
        )

        out = tmp_path / "crystal_wand.yaml"
        save_item_yaml(original, out, item_id="crystal_wand")

        tmpl = load_item_template(out)
        restored = tmpl.create()

        assert restored.name == original.name
        assert restored.color == original.color
        assert sorted(restored.offsets) == sorted(original.offsets)
        assert restored.tags == original.tags
        assert len(restored.components) == len(original.components)
        assert isinstance(restored.components[0], DamageComponent)
        assert restored.components[0].amount == 5
        assert isinstance(restored.components[1], TriggerComponent)
        assert restored.components[1].required_tags == {"magic"}
        # Behavior should be re-bound from the YAML behavior field
        assert hasattr(restored.components[1], "behavior")

    def test_round_trip_minimal(self, tmp_path: Path):
        """Minimal item (no tags, no components) round-trips cleanly."""
        original = Item(name="Pebble", offsets=[(0, 0)], color=(128, 128, 128))
        out = tmp_path / "pebble.yaml"
        save_item_yaml(original, out, item_id="pebble")

        tmpl = load_item_template(out)
        restored = tmpl.create()

        assert restored.name == "Pebble"
        assert restored.color == (128, 128, 128)
        assert restored.tags == set()
        assert restored.components == []

    def test_round_trip_preserves_complex_shape(self, tmp_path: Path):
        original = Item(
            name="Zigzag",
            offsets=[(0, 0), (0, 1), (1, 1), (1, 2)],
            color=(255, 128, 0),
        )
        out = tmp_path / "zigzag.yaml"
        save_item_yaml(original, out, item_id="zigzag")

        tmpl = load_item_template(out)
        restored = tmpl.create()
        assert sorted(restored.offsets) == sorted(original.offsets)


# =================================================================
#  item_yaml_path_for_id()
# =================================================================

class TestItemYamlPathForId:
    def test_finds_existing_file(self, tmp_path: Path):
        d = tmp_path / "items"
        d.mkdir()
        (d / "sword.yaml").write_text(
            "id: sword\nshape: [[0,0]]\ncolor: [0,0,0]\n"
        )
        result = item_yaml_path_for_id("sword", directory=d)
        assert result == d / "sword.yaml"

    def test_returns_new_path_for_unknown_id(self, tmp_path: Path):
        d = tmp_path / "items"
        d.mkdir()
        result = item_yaml_path_for_id("new_item", directory=d)
        assert result == d / "new_item.yaml"
        assert not result.exists()

    def test_finds_file_with_different_name(self, tmp_path: Path):
        """Even if filename doesn't match the id, finds the correct file."""
        d = tmp_path / "items"
        d.mkdir()
        (d / "my_custom_name.yaml").write_text(
            "id: iron_sword\nshape: [[0,0]]\ncolor: [100,100,100]\n"
        )
        result = item_yaml_path_for_id("iron_sword", directory=d)
        assert result == d / "my_custom_name.yaml"

    def test_skips_underscore_files(self, tmp_path: Path):
        d = tmp_path / "items"
        d.mkdir()
        (d / "_schema.yaml").write_text("id: _schema\n")
        result = item_yaml_path_for_id("_schema", directory=d)
        # Should NOT find the underscore file; returns default new path
        assert result == d / "_schema.yaml"

    def test_default_data_dir(self):
        """Should work with the real data/items/ directory."""
        result = item_yaml_path_for_id("l_shape")
        assert result.exists()
        assert result.name == "l_shape.yaml"
