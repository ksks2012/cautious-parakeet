#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ItemListPanel — self-contained UI component for the left-side item list.

Displays one button per loaded ItemTemplate with a colour shape preview.
When the user clicks a button the panel invokes a callback so that the
parent can pick up the item.  All layout constants come from
``backpack_editor.constants``.

This class owns its own ``UIButton`` widgets and preview drawing, but
has **no** knowledge of the grid, property panel, or held-item state.
"""

from __future__ import annotations

from typing import Callable

import pygame
import pygame_gui

from backpack_editor.constants import (
    ITEM_LIST_X,
    ITEM_LIST_Y,
    ITEM_LIST_WIDTH,
    ITEM_LIST_ROW_HEIGHT,
    ITEM_PREVIEW_SIZE,
    ITEM_PREVIEW_X_OFFSET,
    ITEM_PREVIEW_Y_OFFSET,
)
from backpack_editor.item_loader import ItemTemplate

# Type alias for the pick callback.
# Signature: callback(template_id: str, template: ItemTemplate) -> None
OnItemPicked = Callable[[str, ItemTemplate], None]


class ItemListPanel:
    """
    Left-side scrollable list of item templates.

    Parameters
    ----------
    manager : pygame_gui.UIManager
        The shared pygame_gui manager.
    templates : dict[str, ItemTemplate]
        Snapshot of template-id → template to display.
    on_item_picked : OnItemPicked | None
        Optional callback fired when the user clicks an item button.
    """

    def __init__(
        self,
        manager: pygame_gui.UIManager,
        templates: dict[str, ItemTemplate],
        on_item_picked: OnItemPicked | None = None,
    ) -> None:
        self._manager = manager
        self._on_item_picked = on_item_picked

        # Internal button list: [(UIButton, template_id), …]
        self._buttons: list[tuple[pygame_gui.elements.UIButton, str]] = []
        self._templates: dict[str, ItemTemplate] = dict(templates)

        self._build(templates)

    # -----------------------------------------------------------------
    #  Public API
    # -----------------------------------------------------------------

    @property
    def buttons(self) -> list[tuple[pygame_gui.elements.UIButton, str]]:
        """Return the current list of (button, template_id) pairs."""
        return list(self._buttons)

    @property
    def templates(self) -> dict[str, ItemTemplate]:
        """Return the current templates snapshot (read-only copy)."""
        return dict(self._templates)

    def rebuild(self, templates: dict[str, ItemTemplate]) -> None:
        """
        Tear down every button and re-create from *templates*.

        Call this after the catalog has reloaded.
        """
        self._kill_buttons()
        self._templates = dict(templates)
        self._build(templates)

    def handle_button_event(self, ui_element: object) -> bool:
        """
        Check whether *ui_element* is one of our buttons.

        If it is, fire the ``on_item_picked`` callback and return
        ``True`` so the caller knows the event was consumed.
        Otherwise return ``False``.
        """
        for btn, tmpl_id in self._buttons:
            if ui_element is btn:
                tmpl = self._templates.get(tmpl_id)
                if tmpl is not None and self._on_item_picked is not None:
                    self._on_item_picked(tmpl_id, tmpl)
                return True
        return False

    def draw_previews(self, surface: pygame.Surface) -> None:
        """
        Draw small colour shape previews on each item-list button.

        Must be called *after* ``ui_manager.draw_ui()`` so that the
        previews paint on top of the button faces.
        """
        sz = ITEM_PREVIEW_SIZE
        for btn, tmpl_id in self._buttons:
            tmpl = self._templates.get(tmpl_id)
            if tmpl is None:
                continue

            base_x = btn.relative_rect.x + ITEM_PREVIEW_X_OFFSET
            base_y = btn.relative_rect.y + ITEM_PREVIEW_Y_OFFSET
            color = tmpl.color

            for dr, dc in tmpl.shape:
                rect = pygame.Rect(
                    base_x + dc * (sz + 1),
                    base_y + dr * (sz + 1),
                    sz,
                    sz,
                )
                surface.fill(color, rect)
                pygame.draw.rect(surface, (255, 255, 255), rect, 1)

    # -----------------------------------------------------------------
    #  Internal helpers
    # -----------------------------------------------------------------

    def _build(self, templates: dict[str, ItemTemplate]) -> None:
        """Create one UIButton per template."""
        y = ITEM_LIST_Y
        for tmpl_id, tmpl in templates.items():
            display_text = f"      {tmpl.name}"
            btn = pygame_gui.elements.UIButton(
                relative_rect=pygame.Rect(
                    ITEM_LIST_X,
                    y,
                    ITEM_LIST_WIDTH,
                    ITEM_LIST_ROW_HEIGHT - 4,
                ),
                text=display_text,
                manager=self._manager,
            )
            self._buttons.append((btn, tmpl_id))
            y += ITEM_LIST_ROW_HEIGHT

    def _kill_buttons(self) -> None:
        """Destroy all UIButton widgets and clear the internal list."""
        for btn, _ in self._buttons:
            btn.kill()
        self._buttons.clear()
