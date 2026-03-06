#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for the Component system.

Covers:
  - Component creation and summary
  - Round-trip serialisation (to_dict / from_dict)
  - Component registry lookup
  - Item ↔ Component integration (attach, serialise, factory defaults)
  - Save/load backward compatibility (missing 'components' key)
"""

import json
import pytest
from pathlib import Path

from backpack_editor.component import (
    Component,
    component_from_dict,
    component_registry,
    DamageComponent,
    HealComponent,
    TriggerComponent,
    BuffComponent,
)
from backpack_editor.item import (
    Item,
    create_l_shape,
    create_t_shape,
    create_square,
    create_bar,
)
from backpack_editor.grid_model import GridModel
from backpack_editor.save_load import save_grid, load_grid


# =================================================================
#  Component basics
# =================================================================

class TestDamageComponent:
    def test_create_default(self):
        c = DamageComponent()
        assert c.amount == 1
        assert c.type_id == "damage"

    def test_create_custom(self):
        c = DamageComponent(amount=10)
        assert c.amount == 10

    def test_summary(self):
        c = DamageComponent(amount=5)
        assert c.summary() == "Damage +5"

    def test_round_trip(self):
        c = DamageComponent(amount=7)
        d = c.to_dict()
        assert d == {"type": "damage", "amount": 7}
        c2 = DamageComponent.from_dict(d)
        assert c2.amount == 7

    def test_registry_dispatch(self):
        d = {"type": "damage", "amount": 4}
        c = component_from_dict(d)
        assert isinstance(c, DamageComponent)
        assert c.amount == 4


class TestHealComponent:
    def test_create(self):
        c = HealComponent(amount=3)
        assert c.amount == 3
        assert c.type_id == "heal"

    def test_summary(self):
        assert HealComponent(amount=2).summary() == "Heal +2"

    def test_round_trip(self):
        c = HealComponent(amount=8)
        c2 = HealComponent.from_dict(c.to_dict())
        assert c2.amount == 8


class TestTriggerComponent:
    def test_create_default(self):
        c = TriggerComponent()
        assert c.event == "on_adjacent"
        assert c.effect == "none"

    def test_create_custom(self):
        c = TriggerComponent(event="on_place", effect="explode")
        assert c.event == "on_place"
        assert c.effect == "explode"

    def test_summary(self):
        c = TriggerComponent(event="on_adjacent", effect="double_damage")
        assert "on_adjacent" in c.summary()
        assert "double_damage" in c.summary()

    def test_round_trip(self):
        c = TriggerComponent(event="on_remove", effect="heal_all")
        c2 = TriggerComponent.from_dict(c.to_dict())
        assert c2.event == "on_remove"
        assert c2.effect == "heal_all"


class TestBuffComponent:
    def test_create_default(self):
        c = BuffComponent()
        assert c.stat == "armor"
        assert c.value == 1

    def test_create_custom(self):
        c = BuffComponent(stat="speed", value=3)
        assert c.stat == "speed"
        assert c.value == 3

    def test_summary(self):
        c = BuffComponent(stat="luck", value=2)
        assert c.summary() == "Buff luck +2"

    def test_round_trip(self):
        c = BuffComponent(stat="armor", value=5)
        c2 = BuffComponent.from_dict(c.to_dict())
        assert c2.stat == "armor"
        assert c2.value == 5


# =================================================================
#  Registry
# =================================================================

class TestComponentRegistry:
    def test_known_ids(self):
        ids = component_registry.registered_ids
        assert "damage" in ids
        assert "heal" in ids
        assert "trigger" in ids
        assert "buff" in ids

    def test_lookup(self):
        cls = component_registry.get("damage")
        assert cls is DamageComponent

    def test_unknown_raises(self):
        with pytest.raises(KeyError):
            component_registry.get("nonexistent_component")

    def test_contains(self):
        assert "heal" in component_registry
        assert "unknown" not in component_registry

    def test_from_dict_unknown_type(self):
        with pytest.raises(KeyError):
            component_from_dict({"type": "unknown_xyz"})


# =================================================================
#  Item ↔ Component integration
# =================================================================

class TestItemComponents:
    def test_item_default_no_components(self):
        """An item created without explicit components has an empty list."""
        item = Item(name="X", offsets=[(0, 0)])
        assert item.components == []

    def test_item_with_components(self):
        item = Item(
            name="Sword",
            offsets=[(0, 0), (1, 0)],
            color=(200, 50, 50),
            components=[DamageComponent(amount=5), BuffComponent(stat="speed", value=1)],
        )
        assert len(item.components) == 2
        assert isinstance(item.components[0], DamageComponent)
        assert isinstance(item.components[1], BuffComponent)

    def test_item_to_dict_includes_components(self):
        item = Item(
            name="Shield",
            offsets=[(0, 0), (0, 1)],
            components=[HealComponent(amount=3)],
        )
        d = item.to_dict()
        assert "components" in d
        assert len(d["components"]) == 1
        assert d["components"][0]["type"] == "heal"
        assert d["components"][0]["amount"] == 3

    def test_item_round_trip_with_components(self):
        original = Item(
            name="Staff",
            offsets=[(0, 0), (1, 0), (2, 0)],
            color=(100, 100, 200),
            components=[
                DamageComponent(amount=2),
                TriggerComponent(event="on_adjacent", effect="chain_lightning"),
            ],
        )
        original.rotate_cw()
        d = original.to_dict()
        restored = Item.from_dict(d)

        assert restored.name == "Staff"
        assert restored.rotation == 90
        assert len(restored.components) == 2
        assert isinstance(restored.components[0], DamageComponent)
        assert restored.components[0].amount == 2
        assert isinstance(restored.components[1], TriggerComponent)
        assert restored.components[1].effect == "chain_lightning"

    def test_item_from_dict_missing_components_key(self):
        """Backward compat: old save files without 'components' key."""
        d = {
            "name": "Old Item",
            "color": [100, 100, 100],
            "base_offsets": [[0, 0]],
            "rotation": 0,
        }
        item = Item.from_dict(d)
        assert item.components == []

    def test_factory_l_shape_has_damage(self):
        item = create_l_shape()
        assert len(item.components) == 1
        assert isinstance(item.components[0], DamageComponent)

    def test_factory_t_shape_has_trigger(self):
        item = create_t_shape()
        assert len(item.components) == 1
        assert isinstance(item.components[0], TriggerComponent)

    def test_factory_square_has_heal(self):
        item = create_square()
        assert len(item.components) == 1
        assert isinstance(item.components[0], HealComponent)

    def test_factory_bar_has_buff(self):
        item = create_bar()
        assert len(item.components) == 1
        assert isinstance(item.components[0], BuffComponent)


# =================================================================
#  Grid save/load with components
# =================================================================

class TestGridSaveLoadComponents:
    def test_grid_round_trip_preserves_components(self, tmp_path: Path):
        """Place an item with components, save, load, verify."""
        grid = GridModel(rows=4, cols=4)
        item = Item(
            name="Magic Axe",
            offsets=[(0, 0), (1, 0), (0, 1)],
            color=(200, 50, 50),
            components=[
                DamageComponent(amount=6),
                BuffComponent(stat="strength", value=2),
            ],
        )
        grid.place_item(item, 0, 0)

        path = tmp_path / "comp_test.json"
        save_grid(grid, path)

        grid2 = GridModel(rows=4, cols=4)
        load_grid(grid2, path)

        assert len(grid2.placed_items) == 1
        loaded = grid2.placed_items[0].item
        assert loaded.name == "Magic Axe"
        assert len(loaded.components) == 2
        assert isinstance(loaded.components[0], DamageComponent)
        assert loaded.components[0].amount == 6
        assert isinstance(loaded.components[1], BuffComponent)
        assert loaded.components[1].stat == "strength"

    def test_load_old_format_no_components(self, tmp_path: Path):
        """Simulate loading a v1 file that has no 'components' key."""
        path = tmp_path / "old_format.json"
        payload = {
            "version": 1,
            "grid": {
                "rows": 4,
                "cols": 4,
                "placed_items": [
                    {
                        "item": {
                            "name": "Old Sword",
                            "color": [200, 50, 50],
                            "base_offsets": [[0, 0], [1, 0]],
                            "rotation": 0,
                        },
                        "anchor_row": 0,
                        "anchor_col": 0,
                    }
                ],
            },
        }
        with open(path, "w") as f:
            json.dump(payload, f)

        grid = GridModel(rows=4, cols=4)
        load_grid(grid, path)
        loaded = grid.placed_items[0].item
        assert loaded.name == "Old Sword"
        assert loaded.components == []
