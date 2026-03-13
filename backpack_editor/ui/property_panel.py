#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PropertyPanel — self-contained UI component for the item property inspector.

Displays editable fields for name, color, tags, shape, and components
of the currently selected item.  Uses callbacks to communicate with
the parent Editor for operations that require grid or catalog access.

This class owns all property-panel widgets but has **no** knowledge of
the grid, item list, or catalog.
"""

from __future__ import annotations

from typing import Callable

import pygame
import pygame_gui

from backpack_editor.constants import (
    PROP_PANEL_X,
    PROP_PANEL_Y,
    PROP_PANEL_WIDTH,
    PROP_LABEL_WIDTH,
    PROP_ROW_HEIGHT,
    COMP_LIST_Y_OFFSET,
    COMP_ROW_HEIGHT,
)
from backpack_editor.item import Item
from backpack_editor.component import DamageComponent
from backpack_editor.validation import (
    parse_color_string,
    parse_tags_string,
    parse_shape_string,
)

# -- Callback type aliases --
# (new_name) -> (ok, message)
OnRename = Callable[[str], tuple[bool, str]]
# (new_offsets) -> (ok, message)
OnShapeChanged = Callable[[list[tuple[int, int]]], tuple[bool, str]]
# () -> None
OnSaveYaml = Callable[[], None]
# (message, is_error) -> None
OnStatus = Callable[[str, bool], None]

# Maximum number of component rows in the panel
MAX_COMP_LABELS = 6


class PropertyPanel:
    """
    Bottom property inspector for the currently selected item.

    Parameters
    ----------
    manager : pygame_gui.UIManager
        Shared UI manager.
    on_rename : OnRename | None
        Callback ``(new_name) -> (ok, message)``.
    on_shape_changed : OnShapeChanged | None
        Callback ``(new_offsets) -> (ok, message)``.
    on_save_yaml : OnSaveYaml | None
        Callback triggered when the user clicks *Save Item YAML*.
    on_status : OnStatus | None
        Callback ``(message, is_error)`` to relay messages to the
        parent (e.g. for the status bar).
    """

    def __init__(
        self,
        manager: pygame_gui.UIManager,
        *,
        on_rename: OnRename | None = None,
        on_shape_changed: OnShapeChanged | None = None,
        on_save_yaml: OnSaveYaml | None = None,
        on_status: OnStatus | None = None,
    ) -> None:
        self._manager = manager
        self._on_rename = on_rename
        self._on_shape_changed = on_shape_changed
        self._on_save_yaml = on_save_yaml
        self._on_status = on_status

        # The item currently being inspected (None = nothing selected)
        self._item: Item | None = None

        # Build all widgets
        self._build()

        # Start hidden
        self.set_visible(False)

    # =================================================================
    #  Public API
    # =================================================================

    @property
    def item(self) -> Item | None:
        """The item currently shown in the panel, or None."""
        return self._item

    @property
    def text_entries(self) -> list[pygame_gui.elements.UITextEntryLine]:
        """All text entry widgets (for focus checking by the parent)."""
        return [
            self._name_entry,
            self._color_entry,
            self._tag_entry,
            self._shape_entry,
        ]

    @property
    def color_label_rect(self) -> pygame.Rect:
        """Rect of the color label — used by the parent to draw a swatch."""
        return self._color_label.relative_rect

    @property
    def error_label(self) -> pygame_gui.elements.UILabel:
        """The error label widget (read-only access)."""
        return self._error_label

    def select_item(self, item: Item | None) -> None:
        """
        Populate the panel for *item*, or hide if *item* is ``None``.
        """
        self._item = item
        if item is not None:
            self._name_entry.set_text(item.name)
            self._color_entry.set_text(
                f"{item.color[0]}, {item.color[1]}, {item.color[2]}"
            )
            if item.tags:
                self._tag_entry.set_text(", ".join(sorted(item.tags)))
            else:
                self._tag_entry.set_text("")
            shape_str = "  ".join(
                f"{r},{c}" for r, c in item._base_offsets
            )
            self._shape_entry.set_text(shape_str)
            self.set_visible(True)
            self._populate_comp_labels(item.components)
            self._error_label.set_text("")
        else:
            self.set_visible(False)

    def set_visible(self, visible: bool) -> None:
        """Show or hide every widget in the property panel."""
        for widget in self._toggle_widgets:
            if visible:
                widget.show()
            else:
                widget.hide()

        for i in range(MAX_COMP_LABELS):
            if not visible:
                self._comp_labels[i].hide()
                self._comp_del_btns[i].hide()

        if not visible:
            self._error_label.set_text("")

    def handle_button_event(self, ui_element: object) -> bool:
        """
        Check whether *ui_element* belongs to this panel.

        Dispatches to the correct handler and returns ``True`` if the
        event was consumed, ``False`` otherwise.
        """
        if ui_element is self._btn_apply_name:
            self._apply_rename()
            return True
        if ui_element is self._btn_apply_color:
            self._apply_color()
            return True
        if ui_element is self._btn_apply_tags:
            self._apply_tags()
            return True
        if ui_element is self._btn_apply_shape:
            self._apply_shape()
            return True
        if ui_element is self._btn_add_comp:
            self._add_component()
            return True
        if ui_element is self._btn_save_yaml:
            self._do_save_yaml()
            return True
        for i, del_btn in enumerate(self._comp_del_btns):
            if ui_element is del_btn:
                self._delete_component(i)
                return True
        return False

    def handle_text_entry_finished(self, ui_element: object) -> bool:
        """
        Handle a ``UI_TEXT_ENTRY_FINISHED`` event.

        Returns ``True`` if the element belongs to this panel.
        """
        if ui_element is self._name_entry:
            self._apply_rename()
            return True
        if ui_element is self._color_entry:
            self._apply_color()
            return True
        if ui_element is self._tag_entry:
            self._apply_tags()
            return True
        if ui_element is self._shape_entry:
            self._apply_shape()
            return True
        return False

    def draw_swatch(self, surface: pygame.Surface) -> None:
        """
        Draw a colour swatch next to the color label.

        Call *after* ``ui_manager.draw_ui()``.
        """
        if self._item is None:
            return
        color = self._item.color
        label_rect = self._color_label.relative_rect
        swatch_rect = pygame.Rect(
            label_rect.x - 24,
            label_rect.y + 4,
            20,
            20,
        )
        surface.fill(color, swatch_rect)
        pygame.draw.rect(surface, (255, 255, 255), swatch_rect, 1)

    # =================================================================
    #  Status helpers
    # =================================================================

    def show_error(self, msg: str) -> None:
        """Display an error message in the error label and notify parent."""
        self._error_label.set_text(msg)
        if self._on_status:
            self._on_status(msg, True)

    def show_success(self, msg: str) -> None:
        """Clear the error label and send a success message to parent."""
        self._error_label.set_text("")
        if self._on_status:
            self._on_status(msg, False)

    # =================================================================
    #  Apply handlers
    # =================================================================

    def _apply_rename(self) -> None:
        """Read the name entry and apply via callback."""
        if self._item is None:
            return
        new_name = self._name_entry.get_text().strip()
        if not new_name:
            self.show_error("Name must not be empty")
            return
        if self._on_rename:
            ok, message = self._on_rename(new_name)
            if ok:
                self.show_success(message)
            else:
                self.show_error(message)
        else:
            self._item.name = new_name
            self.show_success(f'Renamed to "{new_name}"')

    def _apply_color(self) -> None:
        """Read the color entry and apply it to the item."""
        if self._item is None:
            return
        color = parse_color_string(self._color_entry.get_text())
        if color is None:
            self.show_error("Invalid color. Use format: R, G, B (0-255)")
            return
        self._item.color = color
        self.show_success(f"Color set to {color}")

    def _apply_tags(self) -> None:
        """Read the tags entry and apply to the item."""
        if self._item is None:
            return
        text = self._tag_entry.get_text()
        new_tags = parse_tags_string(text)
        self._item.tags = new_tags
        self.show_success(
            f"Tags: {sorted(new_tags) if new_tags else '(none)'}"
        )

    def _apply_shape(self) -> None:
        """Read the shape entry and relay to callback or apply directly."""
        if self._item is None:
            return
        text = self._shape_entry.get_text()
        offsets = parse_shape_string(text)
        if offsets is None:
            self.show_error("Invalid shape. Use: 0,0  1,0  2,0  2,1")
            return
        if (0, 0) not in offsets:
            self.show_error("Shape must contain the anchor 0,0")
            return
        if self._on_shape_changed:
            ok, message = self._on_shape_changed(offsets)
            if ok:
                self.show_success(message)
            else:
                self.show_error(message)
        else:
            # Fallback: apply directly (for testing without grid)
            self._item._base_offsets = sorted(set(offsets))
            self._item._rotated_cache = {0: list(self._item._base_offsets)}
            self._item._rotation = 0
            self.show_success("Shape updated")

    def _add_component(self) -> None:
        """Add a default DamageComponent to the item."""
        if self._item is None:
            return
        if len(self._item.components) >= MAX_COMP_LABELS:
            self.show_error(f"Max {MAX_COMP_LABELS} components reached")
            return
        self._item.components.append(DamageComponent(amount=1))
        self._populate_comp_labels(self._item.components)
        self.show_success("Added Damage +1 component")

    def _delete_component(self, index: int) -> None:
        """Delete the component at *index* from the item."""
        if self._item is None:
            return
        if 0 <= index < len(self._item.components):
            removed = self._item.components.pop(index)
            self._populate_comp_labels(self._item.components)
            self.show_success(f"Removed: {removed.summary()}")

    def _do_save_yaml(self) -> None:
        """Invoke the save-YAML callback."""
        if self._item is None:
            return
        if self._on_save_yaml:
            self._on_save_yaml()

    # =================================================================
    #  Internal helpers
    # =================================================================

    def _populate_comp_labels(self, components: list) -> None:
        """Fill the component label pool with summary strings."""
        for i in range(MAX_COMP_LABELS):
            lbl = self._comp_labels[i]
            btn = self._comp_del_btns[i]
            if i < len(components):
                lbl.set_text(f"\u2022 {components[i].summary()}")
                lbl.show()
                btn.show()
            else:
                lbl.set_text("")
                lbl.hide()
                btn.hide()

    def _build(self) -> None:
        """Create all property-panel widgets."""
        mgr = self._manager
        x = PROP_PANEL_X
        y = PROP_PANEL_Y
        w = PROP_PANEL_WIDTH
        lbl_w = PROP_LABEL_WIDTH
        entry_w = w - lbl_w - 4 - 80  # leave room for Apply button
        btn_w = 72

        # Section title
        self._title = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(x, y, w, PROP_ROW_HEIGHT),
            text="Properties",
            manager=mgr,
        )
        y += PROP_ROW_HEIGHT + 4

        # --- Name row ---
        self._name_label = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(x, y, lbl_w, PROP_ROW_HEIGHT),
            text="Name:",
            manager=mgr,
        )
        entry_x = x + lbl_w + 4
        self._name_entry = pygame_gui.elements.UITextEntryLine(
            relative_rect=pygame.Rect(entry_x, y, entry_w, PROP_ROW_HEIGHT),
            manager=mgr,
        )
        btn_x = entry_x + entry_w + 4
        self._btn_apply_name = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(btn_x, y, btn_w, PROP_ROW_HEIGHT),
            text="Apply",
            manager=mgr,
        )
        y += PROP_ROW_HEIGHT + 4

        # --- Color row ---
        self._color_label = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(x, y, lbl_w, PROP_ROW_HEIGHT),
            text="Color:",
            manager=mgr,
        )
        self._color_entry = pygame_gui.elements.UITextEntryLine(
            relative_rect=pygame.Rect(entry_x, y, entry_w, PROP_ROW_HEIGHT),
            manager=mgr,
        )
        self._btn_apply_color = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(btn_x, y, btn_w, PROP_ROW_HEIGHT),
            text="Apply",
            manager=mgr,
        )
        y += PROP_ROW_HEIGHT + 4

        # --- Tags row ---
        self._tag_label = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(x, y, lbl_w, PROP_ROW_HEIGHT),
            text="Tags:",
            manager=mgr,
        )
        self._tag_entry = pygame_gui.elements.UITextEntryLine(
            relative_rect=pygame.Rect(entry_x, y, entry_w, PROP_ROW_HEIGHT),
            manager=mgr,
        )
        self._btn_apply_tags = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(btn_x, y, btn_w, PROP_ROW_HEIGHT),
            text="Apply",
            manager=mgr,
        )
        y += PROP_ROW_HEIGHT + 4

        # --- Shape row ---
        self._shape_label = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(x, y, lbl_w, PROP_ROW_HEIGHT),
            text="Shape:",
            manager=mgr,
        )
        self._shape_entry = pygame_gui.elements.UITextEntryLine(
            relative_rect=pygame.Rect(entry_x, y, entry_w, PROP_ROW_HEIGHT),
            manager=mgr,
        )
        self._btn_apply_shape = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(btn_x, y, btn_w, PROP_ROW_HEIGHT),
            text="Apply",
            manager=mgr,
        )
        y += PROP_ROW_HEIGHT + COMP_LIST_Y_OFFSET - 4

        # --- Components section ---
        self._comp_header = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(x, y, w - 90, COMP_ROW_HEIGHT),
            text="Components:",
            manager=mgr,
        )
        self._btn_add_comp = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(x + w - 86, y, 86, COMP_ROW_HEIGHT),
            text="+ Add",
            manager=mgr,
        )
        y += COMP_ROW_HEIGHT + 2

        # Pool of component labels + delete buttons
        self._comp_labels: list[pygame_gui.elements.UILabel] = []
        self._comp_del_btns: list[pygame_gui.elements.UIButton] = []
        for _ in range(MAX_COMP_LABELS):
            lbl = pygame_gui.elements.UILabel(
                relative_rect=pygame.Rect(x + 12, y, w - 56, COMP_ROW_HEIGHT),
                text="",
                manager=mgr,
            )
            del_btn = pygame_gui.elements.UIButton(
                relative_rect=pygame.Rect(x + w - 40, y, 40, COMP_ROW_HEIGHT),
                text="Del",
                manager=mgr,
            )
            self._comp_labels.append(lbl)
            self._comp_del_btns.append(del_btn)
            y += COMP_ROW_HEIGHT + 2

        # --- Save YAML button ---
        y += 4
        self._btn_save_yaml = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(x, y, w, PROP_ROW_HEIGHT),
            text="Save Item YAML",
            manager=mgr,
        )

        # --- Error label ---
        y += PROP_ROW_HEIGHT + 4
        self._error_label = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(x, y, w, PROP_ROW_HEIGHT),
            text="",
            manager=mgr,
        )

        # Collect widgets for show/hide toggling
        self._toggle_widgets = [
            self._title,
            self._name_label,
            self._name_entry,
            self._btn_apply_name,
            self._color_label,
            self._color_entry,
            self._btn_apply_color,
            self._tag_label,
            self._tag_entry,
            self._btn_apply_tags,
            self._shape_label,
            self._shape_entry,
            self._btn_apply_shape,
            self._comp_header,
            self._btn_add_comp,
            self._btn_save_yaml,
            self._error_label,
        ]
