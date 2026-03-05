#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Backward-compatible shim for the old ``backpack_editor.grid`` module.

After the UI / logic separation refactoring the canonical locations are:

* **Logic only** – :mod:`backpack_editor.grid_model`
  (``Cell``, ``PlacedItem``, ``GridModel``)
* **Rendering**  – :mod:`backpack_editor.ui.grid_renderer`
  (``GridRenderer``)

This file re-exports the symbols that existing code (tests,
``save_load``, etc.) imported from ``backpack_editor.grid`` so that
nothing breaks.

``Grid`` is an alias for :class:`~backpack_editor.ui.grid_renderer.GridRenderer`,
which delegates all logic to an inner :class:`GridModel` and adds the
pygame rendering layer — same combined API the old ``Grid`` class had.
"""

from backpack_editor.grid_model import Cell, PlacedItem, GridModel   # noqa: F401
from backpack_editor.ui.grid_renderer import GridRenderer            # noqa: F401

# Keep the name ``Grid`` that all existing code imports.
Grid = GridRenderer
