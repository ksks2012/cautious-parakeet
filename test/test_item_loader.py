#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for the data-driven YAML item loader.

Covers:
  - Single file loading + validation
  - Batch loading from directory
  - ItemTemplate → Item creation
  - Validation error cases (missing fields, bad shape, etc.)
  - Round-trip: YAML → Item → to_dict → from_dict consistency
  - Backward compatibility: SHAPE_FACTORIES populated from YAML
"""

import textwrap
import pytest
from pathlib import Path

from backpack_editor.item_loader import (
    ItemTemplate,
    ItemDefinitionError,
    load_item_template,
    load_item_templates,
    _validate_and_parse,
    create_item,
    reload_item_registry,
)
from backpack_editor.component import (
    DamageComponent,
    HealComponent,
    TriggerComponent,
    BuffComponent,
)
from backpack_editor.item import Item, SHAPE_FACTORIES


# =================================================================
#  Helpers
# =================================================================

def _write_yaml(tmp_path: Path, filename: str, content: str) -> Path:
    """Write YAML content to a file and return the path."""
    p = tmp_path / filename
    p.write_text(textwrap.dedent(content), encoding="utf-8")
    return p


def _make_items_dir(tmp_path: Path, *yamls: str) -> Path:
    """Create a temp items dir with multiple YAML files."""
    d = tmp_path / "items"
    d.mkdir()
    for i, content in enumerate(yamls):
        (d / f"item_{i}.yaml").write_text(
            textwrap.dedent(content), encoding="utf-8"
        )
    return d


# =================================================================
#  Validation & parsing
# =================================================================

class TestValidateAndParse:
    def test_minimal_valid(self):
        data = {
            "id": "test_item",
            "shape": [[0, 0], [1, 0]],
            "color": [255, 0, 0],
        }
        tmpl = _validate_and_parse(data, "test")
        assert tmpl.id == "test_item"
        assert tmpl.name == "test_item"  # defaults to id
        assert tmpl.description == ""
        assert tmpl.shape == [(0, 0), (1, 0)]
        assert tmpl.color == (255, 0, 0)
        assert tmpl.tags == []
        assert tmpl.component_defs == []

    def test_full_fields(self):
        data = {
            "id": "magic_wand",
            "name": "Magic Wand",
            "description": "Zaps enemies.",
            "shape": [[0, 0], [1, 0], [2, 0]],
            "color": [100, 50, 200],
            "tags": ["magic", "weapon"],
            "components": [
                {"type": "damage", "amount": 5},
                {"type": "buff", "stat": "speed", "value": 2},
            ],
            "evolution": {"requires": ["gem"], "result": "arcane_wand"},
        }
        tmpl = _validate_and_parse(data, "test")
        assert tmpl.name == "Magic Wand"
        assert tmpl.description == "Zaps enemies."
        assert tmpl.tags == ["magic", "weapon"]
        assert len(tmpl.component_defs) == 2
        assert tmpl.evolution == {"requires": ["gem"], "result": "arcane_wand"}

    def test_missing_id(self):
        with pytest.raises(ItemDefinitionError, match="missing required field 'id'"):
            _validate_and_parse({"shape": [[0, 0]], "color": [0, 0, 0]})

    def test_missing_shape(self):
        with pytest.raises(ItemDefinitionError, match="missing required field 'shape'"):
            _validate_and_parse({"id": "x", "color": [0, 0, 0]})

    def test_missing_color(self):
        with pytest.raises(ItemDefinitionError, match="missing required field 'color'"):
            _validate_and_parse({"id": "x", "shape": [[0, 0]]})

    def test_empty_shape(self):
        with pytest.raises(ItemDefinitionError, match="non-empty list"):
            _validate_and_parse({"id": "x", "shape": [], "color": [0, 0, 0]})

    def test_shape_missing_anchor(self):
        with pytest.raises(ItemDefinitionError, match="anchor"):
            _validate_and_parse({"id": "x", "shape": [[1, 0]], "color": [0, 0, 0]})

    def test_shape_bad_entry(self):
        with pytest.raises(ItemDefinitionError, match="\\[row, col\\]"):
            _validate_and_parse({"id": "x", "shape": [[0, 0], [1]], "color": [0, 0, 0]})

    def test_color_bad_length(self):
        with pytest.raises(ItemDefinitionError, match="\\[R, G, B\\]"):
            _validate_and_parse({"id": "x", "shape": [[0, 0]], "color": [255, 0]})

    def test_component_missing_type(self):
        with pytest.raises(ItemDefinitionError, match="missing required 'type'"):
            _validate_and_parse({
                "id": "x",
                "shape": [[0, 0]],
                "color": [0, 0, 0],
                "components": [{"amount": 5}],
            })

    def test_component_not_dict(self):
        with pytest.raises(ItemDefinitionError, match="must be a dict"):
            _validate_and_parse({
                "id": "x",
                "shape": [[0, 0]],
                "color": [0, 0, 0],
                "components": ["damage"],
            })


# =================================================================
#  File loading
# =================================================================

class TestLoadItemTemplate:
    def test_load_single_file(self, tmp_path: Path):
        p = _write_yaml(tmp_path, "sword.yaml", """\
            id: sword
            name: Sword
            shape:
              - [0, 0]
              - [1, 0]
            color: [200, 50, 50]
            tags: [weapon]
            components:
              - type: damage
                amount: 4
        """)
        tmpl = load_item_template(p)
        assert tmpl.id == "sword"
        assert tmpl.name == "Sword"
        assert tmpl.shape == [(0, 0), (1, 0)]
        assert tmpl.tags == ["weapon"]
        assert len(tmpl.component_defs) == 1

    def test_load_invalid_yaml_root(self, tmp_path: Path):
        p = _write_yaml(tmp_path, "bad.yaml", "- just a list\n")
        with pytest.raises(ItemDefinitionError, match="root must be a mapping"):
            load_item_template(p)


class TestLoadItemTemplates:
    def test_load_directory(self, tmp_path: Path):
        d = _make_items_dir(
            tmp_path,
            """\
            id: axe
            shape: [[0,0],[1,0]]
            color: [200,100,50]
            """,
            """\
            id: shield
            shape: [[0,0],[0,1],[1,0],[1,1]]
            color: [50,50,200]
            """,
        )
        result = load_item_templates(d)
        assert len(result) == 2
        assert "axe" in result
        assert "shield" in result

    def test_duplicate_id_raises(self, tmp_path: Path):
        d = tmp_path / "items"
        d.mkdir()
        for i in range(2):
            (d / f"dup_{i}.yaml").write_text(
                "id: same_id\nshape: [[0,0]]\ncolor: [0,0,0]\n"
            )
        with pytest.raises(ItemDefinitionError, match="Duplicate item id"):
            load_item_templates(d)

    def test_skips_underscore_files(self, tmp_path: Path):
        d = tmp_path / "items"
        d.mkdir()
        (d / "_schema.yaml").write_text("# schema doc\n")
        (d / "real.yaml").write_text("id: real\nshape: [[0,0]]\ncolor: [0,0,0]\n")
        result = load_item_templates(d)
        assert len(result) == 1
        assert "real" in result

    def test_empty_directory(self, tmp_path: Path):
        d = tmp_path / "empty"
        d.mkdir()
        result = load_item_templates(d)
        assert result == {}


# =================================================================
#  ItemTemplate → Item creation
# =================================================================

class TestItemTemplateCreate:
    def test_create_basic(self):
        tmpl = ItemTemplate(
            id="test",
            name="Test",
            description="A test item.",
            shape=[(0, 0), (1, 0)],
            color=(100, 100, 100),
        )
        item = tmpl.create()
        assert isinstance(item, Item)
        assert item.name == "Test"
        assert item.color == (100, 100, 100)
        assert (0, 0) in item.offsets
        assert (1, 0) in item.offsets
        assert item.tags == set()
        assert item.components == []

    def test_create_with_components(self):
        tmpl = ItemTemplate(
            id="sword",
            name="Sword",
            description="",
            shape=[(0, 0), (1, 0)],
            color=(200, 50, 50),
            tags=["weapon", "metal"],
            component_defs=[
                {"type": "damage", "amount": 7},
                {"type": "buff", "stat": "speed", "value": 1},
            ],
        )
        item = tmpl.create()
        assert item.tags == {"weapon", "metal"}
        assert len(item.components) == 2
        assert isinstance(item.components[0], DamageComponent)
        assert item.components[0].amount == 7
        assert isinstance(item.components[1], BuffComponent)

    def test_create_with_trigger_required_tags(self):
        tmpl = ItemTemplate(
            id="rune",
            name="Rune",
            description="",
            shape=[(0, 0)],
            color=(180, 80, 220),
            component_defs=[{
                "type": "trigger",
                "event": "on_adjacent",
                "effect": "double_damage",
                "required_tags": ["weapon"],
            }],
        )
        item = tmpl.create()
        trig = item.components[0]
        assert isinstance(trig, TriggerComponent)
        assert trig.required_tags == {"weapon"}

    def test_create_produces_independent_instances(self):
        tmpl = ItemTemplate(
            id="x",
            name="X",
            description="",
            shape=[(0, 0)],
            color=(0, 0, 0),
            tags=["a"],
            component_defs=[{"type": "damage", "amount": 1}],
        )
        a = tmpl.create()
        b = tmpl.create()
        a.name = "Modified"
        a.tags.add("b")
        assert b.name == "X"
        assert "b" not in b.tags


# =================================================================
#  Round-trip: YAML file → Item → to_dict → from_dict
# =================================================================

class TestYamlRoundTrip:
    def test_yaml_to_item_to_dict_to_item(self, tmp_path: Path):
        p = _write_yaml(tmp_path, "wand.yaml", """\
            id: wand
            name: Magic Wand
            shape:
              - [0, 0]
              - [1, 0]
              - [2, 0]
            color: [150, 80, 220]
            tags: [magic, weapon]
            components:
              - type: damage
                amount: 5
              - type: trigger
                event: on_adjacent
                effect: amplify
                required_tags: [magic]
        """)
        tmpl = load_item_template(p)
        item1 = tmpl.create()
        item1.rotate_cw()

        d = item1.to_dict()
        item2 = Item.from_dict(d)

        assert item2.name == "Magic Wand"
        assert item2.rotation == 90
        assert item2.tags == {"magic", "weapon"}
        assert len(item2.components) == 2
        assert isinstance(item2.components[0], DamageComponent)
        assert item2.components[0].amount == 5
        assert isinstance(item2.components[1], TriggerComponent)
        assert item2.components[1].required_tags == {"magic"}


# =================================================================
#  Default data directory loading
# =================================================================

class TestDefaultDataDir:
    def test_default_items_load(self):
        """The 4 bundled YAML files in data/items/ should load."""
        templates = load_item_templates()
        assert len(templates) >= 4
        assert "l_shape" in templates
        assert "t_shape" in templates
        assert "square" in templates
        assert "bar" in templates

    def test_default_l_shape_matches_legacy(self):
        """YAML L-Shape should produce the same item as the legacy factory."""
        from backpack_editor.item import create_l_shape
        templates = load_item_templates()
        yaml_item = templates["l_shape"].create()
        legacy_item = create_l_shape()

        assert yaml_item.name == legacy_item.name
        assert yaml_item.color == legacy_item.color
        assert yaml_item.offsets == legacy_item.offsets
        assert yaml_item.tags == legacy_item.tags
        assert len(yaml_item.components) == len(legacy_item.components)
        assert type(yaml_item.components[0]) is type(legacy_item.components[0])

    def test_default_t_shape_trigger_has_required_tags(self):
        templates = load_item_templates()
        item = templates["t_shape"].create()
        triggers = [c for c in item.components if isinstance(c, TriggerComponent)]
        assert len(triggers) == 1
        assert triggers[0].required_tags == {"weapon"}


# =================================================================
#  SHAPE_FACTORIES integration
# =================================================================

class TestShapeFactories:
    def test_shape_factories_populated(self):
        """SHAPE_FACTORIES should contain entries from YAML data."""
        assert len(SHAPE_FACTORIES) >= 4
        assert "L-Shape" in SHAPE_FACTORIES
        assert "T-Shape" in SHAPE_FACTORIES
        assert "Square" in SHAPE_FACTORIES
        assert "Bar" in SHAPE_FACTORIES

    def test_factory_produces_valid_item(self):
        for name, factory in SHAPE_FACTORIES.items():
            item = factory()
            assert isinstance(item, Item)
            assert item.name == name
            assert (0, 0) in item.offsets

    def test_create_item_by_id(self):
        """create_item() should produce an Item from the registry."""
        item = create_item("l_shape")
        assert item.name == "L-Shape"
        assert isinstance(item.components[0], DamageComponent)

    def test_create_item_unknown_raises(self):
        with pytest.raises(KeyError, match="nonexistent"):
            create_item("nonexistent")
