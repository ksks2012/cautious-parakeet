#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for backpack_editor.item
"""

import unittest

import pygame

from backpack_editor.item import (
    Item, create_l_shape, create_t_shape, create_square, create_bar,
    SHAPE_FACTORIES,
)


class TestItemBasic(unittest.TestCase):
    """Basic Item construction and properties."""

    def test_create_with_valid_offsets(self):
        item = Item("test", [(0, 0), (0, 1), (1, 0)])
        self.assertEqual(item.name, "test")
        self.assertEqual(item.cell_count(), 3)

    def test_anchor_must_be_present(self):
        """Offsets that do not include (0,0) should raise."""
        with self.assertRaises(ValueError):
            Item("bad", [(1, 0), (1, 1)])

    def test_duplicate_offsets_are_deduped(self):
        item = Item("dup", [(0, 0), (0, 1), (0, 1), (0, 0)])
        self.assertEqual(item.cell_count(), 2)

    def test_default_rotation_is_zero(self):
        item = Item("x", [(0, 0)])
        self.assertEqual(item.rotation, 0)


class TestItemRotation(unittest.TestCase):
    """Rotation mechanics."""

    def test_rotate_cw_four_times_returns_to_original(self):
        item = create_bar()
        original = item.offsets[:]
        for _ in range(4):
            item.rotate_cw()
        self.assertEqual(item.offsets, original)
        self.assertEqual(item.rotation, 0)

    def test_rotate_ccw_four_times_returns_to_original(self):
        item = create_l_shape()
        original = item.offsets[:]
        for _ in range(4):
            item.rotate_ccw()
        self.assertEqual(item.offsets, original)

    def test_cw_then_ccw_is_identity(self):
        item = create_t_shape()
        original = item.offsets[:]
        item.rotate_cw()
        item.rotate_ccw()
        self.assertEqual(item.offsets, original)

    def test_bar_rotates_to_horizontal(self):
        """A vertical bar rotated 90° CW should become horizontal."""
        bar = create_bar()
        # Original: vertical 4x1
        self.assertEqual(bar.width, 1)
        self.assertEqual(bar.height, 4)
        bar.rotate_cw()
        # After 90° CW: horizontal 1x4
        self.assertEqual(bar.width, 4)
        self.assertEqual(bar.height, 1)

    def test_square_rotation_is_invariant(self):
        """A 2x2 square looks the same at every rotation."""
        sq = create_square()
        base = sq.offsets[:]
        for _ in range(4):
            sq.rotate_cw()
            self.assertEqual(sq.offsets, base)

    def test_l_shape_rotations_are_distinct(self):
        """L-shape should have 4 distinct rotations."""
        item = create_l_shape()
        seen: set[tuple] = set()
        for _ in range(4):
            seen.add(tuple(item.offsets))
            item.rotate_cw()
        self.assertEqual(len(seen), 4)

    def test_rotation_offsets_normalised_to_zero(self):
        """After rotation, min row and min col should be 0."""
        item = create_l_shape()
        for _ in range(4):
            item.rotate_cw()
            rows = [r for r, _ in item.offsets]
            cols = [c for _, c in item.offsets]
            self.assertEqual(min(rows), 0, f"min row != 0 at rot {item.rotation}")
            self.assertEqual(min(cols), 0, f"min col != 0 at rot {item.rotation}")


class TestItemWidthHeight(unittest.TestCase):
    """Bounding-box dimensions."""

    def test_l_shape_dimensions(self):
        item = create_l_shape()
        self.assertEqual(item.width, 2)
        self.assertEqual(item.height, 3)

    def test_t_shape_dimensions(self):
        item = create_t_shape()
        self.assertEqual(item.width, 3)
        self.assertEqual(item.height, 2)

    def test_square_dimensions(self):
        item = create_square()
        self.assertEqual(item.width, 2)
        self.assertEqual(item.height, 2)

    def test_bar_dimensions(self):
        item = create_bar()
        self.assertEqual(item.width, 1)
        self.assertEqual(item.height, 4)


class TestBuiltInShapes(unittest.TestCase):
    """Smoke tests for the factory functions and the SHAPE_FACTORIES dict."""

    def test_all_factories_produce_valid_items(self):
        for name, factory in SHAPE_FACTORIES.items():
            item = factory()
            self.assertIsInstance(item, Item, f"{name} factory broken")
            self.assertGreater(item.cell_count(), 0)
            self.assertIn((0, 0), item.offsets)

    def test_factory_dict_has_four_entries(self):
        self.assertEqual(len(SHAPE_FACTORIES), 4)

    def test_each_shape_has_four_cells(self):
        for name, factory in SHAPE_FACTORIES.items():
            item = factory()
            self.assertEqual(
                item.cell_count(), 4,
                f"{name} should have 4 cells, got {item.cell_count()}",
            )


if __name__ == "__main__":
    unittest.main()
