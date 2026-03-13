#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ToolbarPanel — self-contained UI component for the right-side toolbar.

Contains file-operation buttons (Save / Load / Clear / Reload YAML) and
item-management buttons (New Blank / New Copy / Delete).  Uses callbacks
to communicate with the parent Editor for operations that need grid,
catalog, or selection state.

This class owns its own ``UIButton`` widgets but has **no** knowledge of
the grid, catalog, item list, or property panel.
"""

from __future__ import annotations

from typing import Callable

import pygame
import pygame_gui

from backpack_editor.constants import (
    GRID_ORIGIN_Y,
    PANEL_X,
    PANEL_WIDTH,
)

# -- Callback type aliases --
# () -> None
OnAction = Callable[[], None]

# Button height and vertical gap
_BTN_H = 36
_BTN_GAP = 44


class ToolbarPanel:
    """
    Right-side toolbar with file-operation and item-management buttons.

    Parameters
    ----------
    manager : pygame_gui.UIManager
        Shared UI manager.
    on_save : OnAction | None
        Called when the user clicks *Save*.
    on_load : OnAction | None
        Called when the user clicks *Load*.
    on_clear : OnAction | None
        Called when the user clicks *Clear All*.
    on_reload : OnAction | None
        Called when the user clicks *Reload YAML*.
    on_new_blank : OnAction | None
        Called when the user clicks *New (Blank)*.
    on_new_copy : OnAction | None
        Called when the user clicks *New (Copy)*.
    on_delete : OnAction | None
        Called when the user clicks *Delete Selected Item*.
    """

    def __init__(
        self,
        manager: pygame_gui.UIManager,
        *,
        on_save: OnAction | None = None,
        on_load: OnAction | None = None,
        on_clear: OnAction | None = None,
        on_reload: OnAction | None = None,
        on_new_blank: OnAction | None = None,
        on_new_copy: OnAction | None = None,
        on_delete: OnAction | None = None,
    ) -> None:
        self._manager = manager
        self._on_save = on_save
        self._on_load = on_load
        self._on_clear = on_clear
        self._on_reload = on_reload
        self._on_new_blank = on_new_blank
        self._on_new_copy = on_new_copy
        self._on_delete = on_delete

        self._build()

    # =================================================================
    #  Public API
    # =================================================================

    def handle_button_event(self, ui_element: object) -> bool:
        """
        Check whether *ui_element* belongs to this panel.

        Dispatches to the correct callback and returns ``True`` if the
        event was consumed, ``False`` otherwise.
        """
        handler = self._dispatch.get(id(ui_element))
        if handler is not None:
            cb = handler()
            return True
        return False

    # =================================================================
    #  Internal
    # =================================================================

    def _build(self) -> None:
        """Create all toolbar widgets."""
        mgr = self._manager
        x = PANEL_X
        w = PANEL_WIDTH
        y = GRID_ORIGIN_Y

        # --- File operation buttons ---
        self._btn_save = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(x, y, w, _BTN_H),
            text="Save  (Ctrl+S)",
            manager=mgr,
        )
        y += _BTN_GAP

        self._btn_load = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(x, y, w, _BTN_H),
            text="Load  (Ctrl+O)",
            manager=mgr,
        )
        y += _BTN_GAP

        self._btn_clear = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(x, y, w, _BTN_H),
            text="Clear All",
            manager=mgr,
        )
        y += _BTN_GAP

        self._btn_reload = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(x, y, w, _BTN_H),
            text="Reload YAML",
            manager=mgr,
        )

        # --- Item management section ---
        y += 60
        self._mgmt_title = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(x, y, w, 28),
            text="Item Management",
            manager=mgr,
        )
        y += 32

        half_w = (w - 4) // 2
        self._btn_new_blank = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(x, y, half_w, _BTN_H),
            text="New (Blank)",
            manager=mgr,
        )
        self._btn_new_copy = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(x + half_w + 4, y, half_w, _BTN_H),
            text="New (Copy)",
            manager=mgr,
        )
        y += _BTN_GAP

        self._btn_delete_item = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(x, y, w, _BTN_H),
            text="Delete Selected Item",
            manager=mgr,
        )

        # Build a dispatch table:  id(widget) -> lambda returning callback
        # Using lambdas so we can call the (possibly None) callbacks safely.
        self._dispatch: dict[int, Callable] = {}
        self._register(self._btn_save, self._on_save)
        self._register(self._btn_load, self._on_load)
        self._register(self._btn_clear, self._on_clear)
        self._register(self._btn_reload, self._on_reload)
        self._register(self._btn_new_blank, self._on_new_blank)
        self._register(self._btn_new_copy, self._on_new_copy)
        self._register(self._btn_delete_item, self._on_delete)

    def _register(
        self,
        btn: pygame_gui.elements.UIButton,
        callback: OnAction | None,
    ) -> None:
        """Register a button in the dispatch table."""
        if callback is not None:
            self._dispatch[id(btn)] = callback
