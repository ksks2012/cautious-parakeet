#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit tests for the Editor's placement / preview / removal logic.

These tests exercise the *logic* without opening a real window.
We test through the Grid API which the Editor delegates to.
"""

import unittest
import pygame

from backpack_editor.grid import Grid
from backpack_editor.item import (
    Item, create_l_shape, create_t_shape, create_square, create_bar,
    SHAPE_FACTORIES,
)


class TestPreviewCollision(unittest.TestCase):
    """
    Verify that can_place correctly reflects collision / out-of-bounds
    for every built-in shape at various positions and rotations.
    """

    def setUp(self):
        pygame.init()
        self.grid = Grid(rows=8, cols=8)

    def tearDown(self):
        pygame.quit()

    # -- Basic green / red feedback logic --------------------------------

    def test_preview_ok_on_empty_grid(self):
        """Any shape at (0,0) on an empty 8×8 grid should be OK."""
        for name, factory in SHAPE_FACTORIES.items():
            item = factory()
            self.assertTrue(
                self.grid.can_place(item, 0, 0),
                f"{name} should fit at (0,0) on empty grid",
            )

    def test_preview_blocked_after_place(self):
        """After placing a square at (0,0), same position is blocked."""
        sq = create_square()
        self.grid.place_item(sq, 0, 0)
        sq2 = create_square()
        self.assertFalse(self.grid.can_place(sq2, 0, 0))

    def test_preview_blocked_partial_overlap(self):
        """A T-shape at (0,0) should block an L at (0,1) (share col 1)."""
        t = create_t_shape()  # occupies (0,0)(0,1)(0,2)(1,1)
        self.grid.place_item(t, 0, 0)
        l = create_l_shape()  # occupies (0,0)(1,0)(2,0)(2,1) → shifted to (0,1)
        # At anchor (0,1): cells (0,1)(1,1)(2,1)(2,2) → (0,1) and (1,1) collide
        self.assertFalse(self.grid.can_place(l, 0, 1))

    def test_preview_ok_no_overlap(self):
        """Place square at (0,0), then bar at (0,4) – no overlap."""
        self.grid.place_item(create_square(), 0, 0)
        bar = create_bar()
        self.assertTrue(self.grid.can_place(bar, 0, 4))

    # -- Out-of-bounds checks per shape ----------------------------------

    def test_bar_vertical_out_of_bounds(self):
        bar = create_bar()  # height=4
        self.assertFalse(self.grid.can_place(bar, 5, 0))  # row 5+3=8 → out
        self.assertTrue(self.grid.can_place(bar, 4, 0))   # row 4+3=7 → ok

    def test_bar_horizontal_out_of_bounds(self):
        bar = create_bar()
        bar.rotate_cw()  # now width=4
        self.assertFalse(self.grid.can_place(bar, 0, 5))  # col 5+3=8 → out
        self.assertTrue(self.grid.can_place(bar, 0, 4))   # col 4+3=7 → ok

    def test_l_shape_rotated_out_of_bounds(self):
        l = create_l_shape()
        l.rotate_cw()  # different bounding box
        # Should still respect bounds
        self.assertFalse(
            self.grid.can_place(l, 7, 7),
            "Rotated L at (7,7) must be out-of-bounds",
        )

    # -- Rotation then placement -----------------------------------------

    def test_place_all_rotations_of_t(self):
        """Place T-shape in all 4 rotations without overlapping."""
        positions = [(0, 0), (0, 4), (4, 0), (4, 4)]
        for i, (r, c) in enumerate(positions):
            t = create_t_shape()
            for _ in range(i):
                t.rotate_cw()
            self.assertTrue(
                self.grid.can_place(t, r, c),
                f"T rot={t.rotation} at ({r},{c}) should fit",
            )
            self.grid.place_item(t, r, c)


class TestPlaceAndRemoveFlow(unittest.TestCase):
    """Simulate the place-then-remove workflow the Editor uses."""

    def setUp(self):
        pygame.init()
        self.grid = Grid(rows=8, cols=8)

    def tearDown(self):
        pygame.quit()

    def test_place_remove_place_again(self):
        """Place, remove, then place again at the same spot."""
        sq = create_square()
        placed = self.grid.place_item(sq, 2, 2)
        self.grid.remove_item(placed)
        # The cells should now be free
        sq2 = create_square()
        self.assertTrue(self.grid.can_place(sq2, 2, 2))
        self.grid.place_item(sq2, 2, 2)
        self.assertIsNotNone(self.grid.item_at(2, 2))

    def test_remove_frees_all_cells(self):
        """Removing an L-shape must free every cell it occupied."""
        l = create_l_shape()
        placed = self.grid.place_item(l, 1, 1)
        cells_before = list(placed.absolute_cells)
        self.grid.remove_item(placed)
        for r, c in cells_before:
            self.assertIsNone(self.grid.item_at(r, c))

    def test_remove_one_item_does_not_affect_another(self):
        """Removing item A should not disturb item B."""
        sq_a = create_square()
        placed_a = self.grid.place_item(sq_a, 0, 0)
        sq_b = create_square()
        placed_b = self.grid.place_item(sq_b, 0, 4)
        self.grid.remove_item(placed_a)
        # B should still be there
        for r, c in placed_b.absolute_cells:
            self.assertIs(self.grid.item_at(r, c), placed_b)

    def test_continuous_placement_preserves_rotation(self):
        """
        Simulate the Editor's 'continuous placement' behaviour:
        after placing, create a fresh copy with the same rotation.
        """
        bar = create_bar()
        bar.rotate_cw()  # horizontal
        rot_before = bar._rotation

        self.grid.place_item(bar, 0, 0)

        # Create a fresh bar and apply the same rotation
        bar2 = create_bar()
        for _ in range(rot_before):
            bar2.rotate_cw()

        self.assertEqual(bar2.offsets, bar.offsets)
        self.assertTrue(self.grid.can_place(bar2, 1, 0))
        self.grid.place_item(bar2, 1, 0)

    def test_fill_row_then_verify_blocked(self):
        """Fill row 0 with two horizontal bars, then verify no room."""
        bar1 = create_bar()
        bar1.rotate_cw()
        self.grid.place_item(bar1, 0, 0)  # cols 0-3

        bar2 = create_bar()
        bar2.rotate_cw()
        self.grid.place_item(bar2, 0, 4)  # cols 4-7

        # Row 0 is full – nothing should fit there
        for c in range(8):
            sq = create_square()
            self.assertFalse(self.grid.can_place(sq, 0, c))


class TestEdgeCases(unittest.TestCase):
    """Boundary and edge-case tests."""

    def setUp(self):
        pygame.init()
        self.grid = Grid(rows=8, cols=8)

    def tearDown(self):
        pygame.quit()

    def test_place_at_bottom_right_corner(self):
        """A 1-cell item at the very last cell should work."""
        single = Item("dot", [(0, 0)], color=(255, 255, 255))
        self.assertTrue(self.grid.can_place(single, 7, 7))
        self.grid.place_item(single, 7, 7)
        self.assertIsNotNone(self.grid.item_at(7, 7))

    def test_negative_anchor_rejected(self):
        sq = create_square()
        self.assertFalse(self.grid.can_place(sq, -1, 0))
        self.assertFalse(self.grid.can_place(sq, 0, -1))

    def test_place_square_at_max_valid_corner(self):
        """2×2 square at (6,6) should fit (occupies 6-7, 6-7)."""
        sq = create_square()
        self.assertTrue(self.grid.can_place(sq, 6, 6))
        self.grid.place_item(sq, 6, 6)

    def test_place_square_one_past_max(self):
        """2×2 square at (7,7) goes out → rejected."""
        sq = create_square()
        self.assertFalse(self.grid.can_place(sq, 7, 7))


if __name__ == "__main__":
    unittest.main()
