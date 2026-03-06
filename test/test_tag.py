#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for the Tag system.

Covers:
  - Item tag creation and query helpers
  - Tag serialisation round-trip
  - TriggerComponent.required_tags + matches()
  - Factory defaults
  - Save/load backward compatibility (missing 'tags' key)
  - Grid-level adjacency trigger with tag filtering
"""

import json
import pytest
from pathlib import Path

from backpack_editor.component import (
    TriggerComponent,
    DamageComponent,
    component_from_dict,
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
#  Item tag basics
# =================================================================

class TestItemTags:
    def test_default_no_tags(self):
        item = Item(name="Plain", offsets=[(0, 0)])
        assert item.tags == set()

    def test_create_with_tags_set(self):
        item = Item(name="Axe", offsets=[(0, 0)], tags={"weapon", "metal"})
        assert item.tags == {"weapon", "metal"}

    def test_create_with_tags_list(self):
        """Accept any iterable, not only set."""
        item = Item(name="Axe", offsets=[(0, 0)], tags=["weapon", "metal"])
        assert item.tags == {"weapon", "metal"}

    def test_has_tag_true(self):
        item = Item(name="Axe", offsets=[(0, 0)], tags={"weapon"})
        assert item.has_tag("weapon") is True

    def test_has_tag_false(self):
        item = Item(name="Axe", offsets=[(0, 0)], tags={"weapon"})
        assert item.has_tag("organic") is False

    def test_has_any_tag_match(self):
        item = Item(name="Axe", offsets=[(0, 0)], tags={"weapon", "metal"})
        assert item.has_any_tag({"organic", "weapon"}) is True

    def test_has_any_tag_no_match(self):
        item = Item(name="Axe", offsets=[(0, 0)], tags={"weapon", "metal"})
        assert item.has_any_tag({"organic", "wood"}) is False

    def test_has_any_tag_empty_query(self):
        item = Item(name="Axe", offsets=[(0, 0)], tags={"weapon"})
        assert item.has_any_tag(set()) is False

    def test_has_all_tags_true(self):
        item = Item(name="X", offsets=[(0, 0)], tags={"a", "b", "c"})
        assert item.has_all_tags({"a", "c"}) is True

    def test_has_all_tags_false(self):
        item = Item(name="X", offsets=[(0, 0)], tags={"a", "b"})
        assert item.has_all_tags({"a", "c"}) is False

    def test_has_all_tags_empty_query(self):
        item = Item(name="X", offsets=[(0, 0)], tags={"a"})
        assert item.has_all_tags(set()) is True

    def test_mutate_tags_at_runtime(self):
        item = Item(name="X", offsets=[(0, 0)], tags={"a"})
        item.tags.add("b")
        assert item.has_tag("b")
        item.tags.discard("a")
        assert not item.has_tag("a")


# =================================================================
#  Tag serialisation
# =================================================================

class TestTagSerialisation:
    def test_to_dict_includes_tags(self):
        item = Item(name="X", offsets=[(0, 0)], tags={"b", "a"})
        d = item.to_dict()
        assert "tags" in d
        # Should be a sorted list for deterministic JSON
        assert d["tags"] == ["a", "b"]

    def test_round_trip(self):
        original = Item(
            name="Sword",
            offsets=[(0, 0), (1, 0)],
            tags={"weapon", "metal", "sharp"},
        )
        restored = Item.from_dict(original.to_dict())
        assert restored.tags == {"weapon", "metal", "sharp"}

    def test_from_dict_missing_tags_key(self):
        """Backward compat: old save data without 'tags'."""
        d = {
            "name": "Old",
            "color": [100, 100, 100],
            "base_offsets": [[0, 0]],
            "rotation": 0,
        }
        item = Item.from_dict(d)
        assert item.tags == set()

    def test_empty_tags_serialisation(self):
        item = Item(name="X", offsets=[(0, 0)])
        d = item.to_dict()
        assert d["tags"] == []
        restored = Item.from_dict(d)
        assert restored.tags == set()


# =================================================================
#  TriggerComponent + required_tags
# =================================================================

class TestTriggerRequiredTags:
    def test_default_no_required_tags(self):
        t = TriggerComponent()
        assert t.required_tags == set()

    def test_create_with_required_tags(self):
        t = TriggerComponent(required_tags={"weapon", "metal"})
        assert t.required_tags == {"weapon", "metal"}

    def test_matches_no_restriction(self):
        """Empty required_tags matches any item."""
        t = TriggerComponent()
        assert t.matches(set()) is True
        assert t.matches({"weapon"}) is True

    def test_matches_satisfied(self):
        t = TriggerComponent(required_tags={"weapon"})
        assert t.matches({"weapon", "metal"}) is True

    def test_matches_not_satisfied(self):
        t = TriggerComponent(required_tags={"weapon"})
        assert t.matches({"organic"}) is False

    def test_matches_partial_subset(self):
        t = TriggerComponent(required_tags={"weapon", "metal"})
        assert t.matches({"weapon"}) is False  # missing "metal"
        assert t.matches({"weapon", "metal", "sharp"}) is True

    def test_summary_with_tags(self):
        t = TriggerComponent(
            event="on_adjacent",
            effect="double_damage",
            required_tags={"weapon"},
        )
        s = t.summary()
        assert "weapon" in s
        assert "needs" in s

    def test_summary_without_tags(self):
        t = TriggerComponent(event="on_adjacent", effect="explode")
        s = t.summary()
        assert "needs" not in s

    def test_round_trip(self):
        t = TriggerComponent(
            event="on_place",
            effect="ignite",
            required_tags={"wood", "organic"},
        )
        d = t.to_dict()
        assert set(d["required_tags"]) == {"wood", "organic"}
        t2 = TriggerComponent.from_dict(d)
        assert t2.required_tags == {"wood", "organic"}
        assert t2.event == "on_place"
        assert t2.effect == "ignite"

    def test_round_trip_via_registry(self):
        d = {
            "type": "trigger",
            "event": "on_adjacent",
            "effect": "freeze",
            "required_tags": ["ice"],
        }
        c = component_from_dict(d)
        assert isinstance(c, TriggerComponent)
        assert c.required_tags == {"ice"}

    def test_from_dict_missing_required_tags(self):
        """Backward compat: old trigger without required_tags key."""
        d = {
            "type": "trigger",
            "event": "on_adjacent",
            "effect": "explode",
        }
        t = TriggerComponent.from_dict(d)
        assert t.required_tags == set()


# =================================================================
#  Factory defaults
# =================================================================

class TestFactoryTags:
    def test_l_shape_tags(self):
        item = create_l_shape()
        assert "weapon" in item.tags
        assert "metal" in item.tags

    def test_t_shape_tags(self):
        item = create_t_shape()
        assert "magic" in item.tags

    def test_t_shape_trigger_has_required_tags(self):
        """The T-shape's trigger should require 'weapon' tag."""
        item = create_t_shape()
        triggers = [c for c in item.components if isinstance(c, TriggerComponent)]
        assert len(triggers) == 1
        assert triggers[0].required_tags == {"weapon"}

    def test_square_tags(self):
        item = create_square()
        assert "consumable" in item.tags
        assert "organic" in item.tags

    def test_bar_tags(self):
        item = create_bar()
        assert "armor" in item.tags
        assert "metal" in item.tags


# =================================================================
#  Grid save/load with tags
# =================================================================

class TestGridSaveLoadTags:
    def test_round_trip_preserves_tags(self, tmp_path: Path):
        grid = GridModel(rows=4, cols=4)
        item = Item(
            name="Tagged Sword",
            offsets=[(0, 0), (1, 0)],
            color=(200, 50, 50),
            tags={"weapon", "sharp", "metal"},
        )
        grid.place_item(item, 0, 0)
        path = tmp_path / "tag_test.json"
        save_grid(grid, path)

        grid2 = GridModel(rows=4, cols=4)
        load_grid(grid2, path)
        loaded = grid2.placed_items[0].item
        assert loaded.tags == {"weapon", "sharp", "metal"}

    def test_load_old_format_no_tags(self, tmp_path: Path):
        """Simulate loading a file from before the tag system."""
        path = tmp_path / "old.json"
        payload = {
            "version": 1,
            "grid": {
                "rows": 4,
                "cols": 4,
                "placed_items": [
                    {
                        "item": {
                            "name": "Old Axe",
                            "color": [200, 50, 50],
                            "base_offsets": [[0, 0]],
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
        assert loaded.tags == set()


# =================================================================
#  Adjacency trigger interaction (integration test)
# =================================================================

class TestAdjacentTriggerInteraction:
    """
    Integration tests demonstrating how tags + TriggerComponent work
    together at the grid level to decide whether a trigger fires.
    """

    @staticmethod
    def _find_triggers(item: Item) -> list[TriggerComponent]:
        return [c for c in item.components if isinstance(c, TriggerComponent)]

    def test_trigger_fires_for_matching_neighbour(self):
        """
        T-Shape trigger requires 'weapon'; L-Shape has 'weapon' tag →
        trigger should match.
        """
        grid = GridModel(rows=8, cols=8)
        t_item = create_t_shape()   # trigger needs {"weapon"}
        l_item = create_l_shape()   # tags: {"weapon", "metal"}

        grid.place_item(t_item, 0, 0)
        grid.place_item(l_item, 0, 3)

        # Simulate adjacency check: iterate all placed items
        triggers = self._find_triggers(t_item)
        assert len(triggers) == 1
        assert triggers[0].matches(l_item.tags) is True

    def test_trigger_does_not_fire_for_non_matching_neighbour(self):
        """
        T-Shape trigger requires 'weapon'; Square has 'consumable'/'organic'
        → trigger should NOT match.
        """
        grid = GridModel(rows=8, cols=8)
        t_item = create_t_shape()
        sq_item = create_square()   # tags: {"consumable", "organic"}

        grid.place_item(t_item, 0, 0)
        grid.place_item(sq_item, 0, 3)

        triggers = self._find_triggers(t_item)
        assert triggers[0].matches(sq_item.tags) is False

    def test_unrestricted_trigger_matches_everything(self):
        """A trigger with no required_tags fires for any neighbour."""
        trigger = TriggerComponent(event="on_adjacent", effect="glow")
        no_tag_item = Item(name="Rock", offsets=[(0, 0)])
        tagged_item = Item(name="Gem", offsets=[(0, 0)], tags={"magic"})

        assert trigger.matches(no_tag_item.tags) is True
        assert trigger.matches(tagged_item.tags) is True
