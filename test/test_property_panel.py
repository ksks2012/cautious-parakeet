#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for the property panel feature:
  - Item selection
  - Renaming via GridModel.rename_item()
  - Rename round-trip through save/load
"""

import json
import os
import tempfile
import unittest

import pygame

from backpack_editor.grid import Grid
from backpack_editor.grid_model import GridModel, PlacedItem
from backpack_editor.item import (
    Item, create_l_shape, create_t_shape, create_square, create_bar,
)
from backpack_editor.save_load import save_grid, load_grid


class TestRenameItem(unittest.TestCase):
    """GridModel.rename_item() logic."""

    def setUp(self):
        self.model = GridModel(rows=8, cols=8)

    def test_rename_basic(self):
        sq = create_square()
        placed = self.model.place_item(sq, 0, 0)
        self.assertEqual(placed.item.name, "Square")
        self.model.rename_item(placed, "My Shield")
        self.assertEqual(placed.item.name, "My Shield")

    def test_rename_strips_whitespace(self):
        sq = create_square()
        placed = self.model.place_item(sq, 0, 0)
        self.model.rename_item(placed, "  Padded Name  ")
        self.assertEqual(placed.item.name, "Padded Name")

    def test_rename_empty_raises(self):
        sq = create_square()
        placed = self.model.place_item(sq, 0, 0)
        with self.assertRaises(ValueError):
            self.model.rename_item(placed, "")

    def test_rename_whitespace_only_raises(self):
        sq = create_square()
        placed = self.model.place_item(sq, 0, 0)
        with self.assertRaises(ValueError):
            self.model.rename_item(placed, "   ")

    def test_rename_does_not_affect_placement(self):
        """Renaming should not change the item's position or occupancy."""
        l = create_l_shape()
        placed = self.model.place_item(l, 1, 1)
        cells_before = sorted(placed.absolute_cells)
        self.model.rename_item(placed, "Renamed-L")
        cells_after = sorted(placed.absolute_cells)
        self.assertEqual(cells_before, cells_after)
        # Still findable via item_at
        for r, c in cells_after:
            self.assertIs(self.model.item_at(r, c), placed)

    def test_rename_multiple_items_independently(self):
        sq = create_square()
        p1 = self.model.place_item(sq, 0, 0)
        bar = create_bar()
        p2 = self.model.place_item(bar, 0, 4)
        self.model.rename_item(p1, "Shield")
        self.model.rename_item(p2, "Sword")
        self.assertEqual(p1.item.name, "Shield")
        self.assertEqual(p2.item.name, "Sword")


class TestRenameWithRenderer(unittest.TestCase):
    """rename_item delegated through GridRenderer (the Grid alias)."""

    def setUp(self):
        pygame.init()
        self.grid = Grid(rows=8, cols=8)

    def tearDown(self):
        pygame.quit()

    def test_rename_via_grid_alias(self):
        sq = create_square()
        placed = self.grid.place_item(sq, 2, 2)
        self.grid.rename_item(placed, "Armour")
        self.assertEqual(placed.item.name, "Armour")


class TestRenameSaveLoad(unittest.TestCase):
    """Renamed items survive a save/load cycle."""

    def setUp(self):
        pygame.init()
        self.grid = Grid(rows=8, cols=8)
        self._tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        pygame.quit()
        import shutil
        shutil.rmtree(self._tmpdir, ignore_errors=True)

    def _tmp(self, name: str) -> str:
        return os.path.join(self._tmpdir, name)

    def test_renamed_item_persists_after_save_load(self):
        sq = create_square()
        placed = self.grid.place_item(sq, 3, 3)
        self.grid.rename_item(placed, "Magic Stone")

        fpath = self._tmp("rename.json")
        save_grid(self.grid.model, fpath)

        new_grid = Grid(rows=8, cols=8)
        load_grid(new_grid.model, fpath)

        self.assertEqual(len(new_grid.placed_items), 1)
        restored = new_grid.placed_items[0]
        self.assertEqual(restored.item.name, "Magic Stone")
        self.assertEqual(restored.anchor_row, 3)
        self.assertEqual(restored.anchor_col, 3)

    def test_multiple_renamed_items_persist(self):
        l = create_l_shape()
        p1 = self.grid.place_item(l, 0, 0)
        self.grid.rename_item(p1, "Corner Piece")

        bar = create_bar()
        bar.rotate_cw()
        p2 = self.grid.place_item(bar, 4, 0)
        self.grid.rename_item(p2, "Long Stick")

        fpath = self._tmp("multi.json")
        save_grid(self.grid.model, fpath)

        new_grid = Grid(rows=8, cols=8)
        load_grid(new_grid.model, fpath)

        names = sorted(p.item.name for p in new_grid.placed_items)
        self.assertEqual(names, ["Corner Piece", "Long Stick"])


class TestSelectionLogic(unittest.TestCase):
    """Test the selection-related query flow (pure model level)."""

    def setUp(self):
        self.model = GridModel(rows=8, cols=8)

    def test_item_at_returns_placed_for_selection(self):
        """item_at is used by the editor to decide what to select."""
        sq = create_square()
        placed = self.model.place_item(sq, 2, 2)
        # Click on any cell of the square → returns the placed item
        for r, c in placed.absolute_cells:
            self.assertIs(self.model.item_at(r, c), placed)

    def test_item_at_empty_returns_none(self):
        """Clicking on empty cell → None (deselect)."""
        self.assertIsNone(self.model.item_at(0, 0))

    def test_remove_selected_then_query(self):
        """After removing a selected item, item_at should return None."""
        sq = create_square()
        placed = self.model.place_item(sq, 0, 0)
        self.model.remove_item(placed)
        for r, c in placed.absolute_cells:
            self.assertIsNone(self.model.item_at(r, c))


if __name__ == "__main__":
    unittest.main()
