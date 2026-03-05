#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for JSON save / load functionality.

Tests cover:
  - Item serialisation round-trip (to_dict / from_dict)
  - Grid serialisation round-trip (to_dict / load_from_dict)
  - File I/O via save_grid / load_grid
  - Edge cases: empty grid, rotated items, multiple items,
    version mismatch, size mismatch, missing file
"""

import json
import os
import tempfile
import unittest

import pygame

from backpack_editor.grid import Grid
from backpack_editor.item import (
    Item,
    create_l_shape,
    create_t_shape,
    create_square,
    create_bar,
    SHAPE_FACTORIES,
)
from backpack_editor.save_load import save_grid, load_grid, SAVE_VERSION


class TestItemSerialisation(unittest.TestCase):
    """Item.to_dict() / Item.from_dict() round-trip."""

    def test_round_trip_no_rotation(self):
        original = create_l_shape()
        data = original.to_dict()
        restored = Item.from_dict(data)
        self.assertEqual(restored.name, original.name)
        self.assertEqual(restored.color, original.color)
        self.assertEqual(restored.offsets, original.offsets)
        self.assertEqual(restored.rotation, 0)

    def test_round_trip_with_rotation(self):
        original = create_t_shape()
        original.rotate_cw()
        original.rotate_cw()  # 180°
        data = original.to_dict()
        restored = Item.from_dict(data)
        self.assertEqual(restored.rotation, 180)
        self.assertEqual(restored.offsets, original.offsets)

    def test_round_trip_all_rotations(self):
        """Every rotation of every shape should survive a round-trip."""
        for name, factory in SHAPE_FACTORIES.items():
            for n_rot in range(4):
                item = factory()
                for _ in range(n_rot):
                    item.rotate_cw()
                data = item.to_dict()
                restored = Item.from_dict(data)
                self.assertEqual(
                    restored.offsets, item.offsets,
                    f"{name} rot={item.rotation} offsets mismatch after round-trip",
                )

    def test_to_dict_is_json_serialisable(self):
        item = create_bar()
        item.rotate_cw()
        data = item.to_dict()
        # Should not raise
        json_str = json.dumps(data)
        self.assertIsInstance(json_str, str)

    def test_dict_contains_expected_keys(self):
        data = create_square().to_dict()
        for key in ("name", "color", "base_offsets", "rotation"):
            self.assertIn(key, data)

    def test_custom_item_round_trip(self):
        """A user-defined non-built-in shape should also round-trip."""
        custom = Item(
            name="Zigzag",
            offsets=[(0, 0), (0, 1), (1, 1), (1, 2)],
            color=(255, 128, 0),
        )
        custom.rotate_cw()
        data = custom.to_dict()
        restored = Item.from_dict(data)
        self.assertEqual(restored.name, "Zigzag")
        self.assertEqual(restored.offsets, custom.offsets)
        self.assertEqual(restored.color, (255, 128, 0))


class TestGridSerialisation(unittest.TestCase):
    """Grid.to_dict() / Grid.load_from_dict() round-trip."""

    def setUp(self):
        pygame.init()
        self.grid = Grid(rows=8, cols=8)

    def tearDown(self):
        pygame.quit()

    def test_empty_grid_round_trip(self):
        data = self.grid.to_dict()
        self.assertEqual(data["rows"], 8)
        self.assertEqual(data["cols"], 8)
        self.assertEqual(len(data["placed_items"]), 0)
        # Load back
        self.grid.load_from_dict(data)
        self.assertEqual(len(self.grid.placed_items), 0)

    def test_single_item_round_trip(self):
        sq = create_square()
        self.grid.place_item(sq, 2, 3)
        data = self.grid.to_dict()

        # Clear and reload
        self.grid.clear()
        self.grid.load_from_dict(data)

        self.assertEqual(len(self.grid.placed_items), 1)
        placed = self.grid.placed_items[0]
        self.assertEqual(placed.anchor_row, 2)
        self.assertEqual(placed.anchor_col, 3)
        self.assertEqual(placed.item.name, "Square")

    def test_multiple_items_round_trip(self):
        self.grid.place_item(create_l_shape(), 0, 0)
        t = create_t_shape()
        t.rotate_cw()
        self.grid.place_item(t, 0, 4)
        bar = create_bar()
        bar.rotate_cw()
        self.grid.place_item(bar, 4, 0)

        data = self.grid.to_dict()
        self.assertEqual(len(data["placed_items"]), 3)

        self.grid.clear()
        self.grid.load_from_dict(data)
        self.assertEqual(len(self.grid.placed_items), 3)

        # Verify occupancy
        self.assertIsNotNone(self.grid.item_at(0, 0))  # L
        self.assertIsNotNone(self.grid.item_at(1, 4))  # T (rotated: occupies (1,4))
        self.assertIsNotNone(self.grid.item_at(4, 0))  # Bar

    def test_rotated_item_preserves_rotation(self):
        bar = create_bar()
        bar.rotate_cw()  # horizontal
        self.grid.place_item(bar, 0, 0)
        data = self.grid.to_dict()

        self.grid.clear()
        self.grid.load_from_dict(data)

        placed = self.grid.placed_items[0]
        self.assertEqual(placed.item.rotation, 90)
        # Horizontal bar occupies (0,0)..(0,3)
        expected = [(0, 0), (0, 1), (0, 2), (0, 3)]
        self.assertEqual(sorted(placed.absolute_cells), expected)

    def test_load_clears_existing_items(self):
        """load_from_dict should wipe whatever was on the grid first."""
        self.grid.place_item(create_square(), 0, 0)
        self.grid.place_item(create_square(), 0, 4)

        # Save with 2 items, then place a third
        data = self.grid.to_dict()
        self.grid.place_item(create_bar(), 4, 0)
        self.assertEqual(len(self.grid.placed_items), 3)

        # Load should restore to 2
        self.grid.load_from_dict(data)
        self.assertEqual(len(self.grid.placed_items), 2)

    def test_size_mismatch_raises(self):
        data = self.grid.to_dict()
        data["rows"] = 4  # mismatch
        with self.assertRaises(ValueError):
            self.grid.load_from_dict(data)

    def test_to_dict_is_json_serialisable(self):
        self.grid.place_item(create_l_shape(), 0, 0)
        data = self.grid.to_dict()
        json_str = json.dumps(data)
        self.assertIsInstance(json_str, str)


class TestSaveLoadFile(unittest.TestCase):
    """File-level save_grid / load_grid."""

    def setUp(self):
        pygame.init()
        self.grid = Grid(rows=8, cols=8)
        # Use a temporary directory for file tests
        self._tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        pygame.quit()
        # Clean up temp files
        import shutil
        shutil.rmtree(self._tmpdir, ignore_errors=True)

    def _tmp(self, name: str) -> str:
        return os.path.join(self._tmpdir, name)

    def test_save_creates_file(self):
        path = save_grid(self.grid, self._tmp("test"))
        self.assertTrue(path.exists())
        self.assertEqual(path.suffix, ".json")

    def test_save_load_empty_grid(self):
        fpath = self._tmp("empty.json")
        save_grid(self.grid, fpath)
        new_grid = Grid(rows=8, cols=8)
        load_grid(new_grid, fpath)
        self.assertEqual(len(new_grid.placed_items), 0)

    def test_save_load_with_items(self):
        l = create_l_shape()
        l.rotate_cw()
        self.grid.place_item(l, 1, 1)
        self.grid.place_item(create_square(), 5, 5)

        fpath = self._tmp("items.json")
        save_grid(self.grid, fpath)

        new_grid = Grid(rows=8, cols=8)
        load_grid(new_grid, fpath)
        self.assertEqual(len(new_grid.placed_items), 2)

        # Check that the L-shape was restored with rotation
        placed_l = new_grid.placed_items[0]
        self.assertEqual(placed_l.item.name, "L-Shape")
        self.assertEqual(placed_l.item.rotation, 90)
        self.assertEqual(placed_l.anchor_row, 1)
        self.assertEqual(placed_l.anchor_col, 1)

    def test_save_appends_json_extension(self):
        path = save_grid(self.grid, self._tmp("no_ext"))
        self.assertEqual(path.name, "no_ext.json")

    def test_save_keeps_json_extension(self):
        path = save_grid(self.grid, self._tmp("has.json"))
        self.assertEqual(path.name, "has.json")

    def test_load_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            load_grid(self.grid, self._tmp("nonexistent.json"))

    def test_load_bad_version_raises(self):
        fpath = self._tmp("bad_version.json")
        payload = {"version": 999, "grid": self.grid.to_dict()}
        with open(fpath, "w") as f:
            json.dump(payload, f)
        with self.assertRaises(ValueError):
            load_grid(self.grid, fpath)

    def test_load_wrong_grid_size_raises(self):
        """Save an 8×8 grid, then try to load into a 4×4 grid."""
        fpath = self._tmp("size.json")
        save_grid(self.grid, fpath)
        small_grid = Grid(rows=4, cols=4)
        with self.assertRaises(ValueError):
            load_grid(small_grid, fpath)

    def test_file_content_is_valid_json(self):
        self.grid.place_item(create_bar(), 0, 0)
        fpath = self._tmp("valid.json")
        save_grid(self.grid, fpath)
        with open(fpath, "r") as f:
            data = json.load(f)
        self.assertEqual(data["version"], SAVE_VERSION)
        self.assertIn("grid", data)
        self.assertIn("placed_items", data["grid"])

    def test_overwrite_existing_file(self):
        """Saving twice to the same path should overwrite."""
        fpath = self._tmp("overwrite.json")
        self.grid.place_item(create_square(), 0, 0)
        save_grid(self.grid, fpath)

        self.grid.clear()
        self.grid.place_item(create_bar(), 2, 2)
        save_grid(self.grid, fpath)

        new_grid = Grid(rows=8, cols=8)
        load_grid(new_grid, fpath)
        self.assertEqual(len(new_grid.placed_items), 1)
        self.assertEqual(new_grid.placed_items[0].item.name, "Bar")

    def test_save_load_preserves_all_four_shapes(self):
        """Place all 4 built-in shapes and verify full round-trip."""
        self.grid.place_item(create_l_shape(), 0, 0)
        self.grid.place_item(create_t_shape(), 0, 4)
        sq = create_square()
        self.grid.place_item(sq, 4, 0)
        bar = create_bar()
        bar.rotate_cw()
        self.grid.place_item(bar, 4, 4)

        fpath = self._tmp("all_shapes.json")
        save_grid(self.grid, fpath)

        new_grid = Grid(rows=8, cols=8)
        load_grid(new_grid, fpath)

        names = sorted(p.item.name for p in new_grid.placed_items)
        self.assertEqual(names, ["Bar", "L-Shape", "Square", "T-Shape"])


if __name__ == "__main__":
    unittest.main()
