#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Main editor application – ties together the grid, UI, and game loop.

Interaction
-----------
* **Right panel** – click a shape button to pick it up.
* **Mouse move** – the picked shape follows the cursor as a preview,
  snapped to the nearest grid cell.  Green = valid, red = collision.
* **R key** – rotate the held item 90° CW.
* **Left click on grid** – place the item (if valid).
* **Right click on grid** – remove the item under the cursor.
* **Escape** – cancel (drop) the currently held item.
"""

import pygame
import pygame_gui

from backpack_editor.constants import (
    WINDOW_WIDTH, WINDOW_HEIGHT, WINDOW_TITLE, FPS,
    COLOR_BG, COLOR_TITLE_TEXT, TITLE_FONT_SIZE,
    GRID_ORIGIN_X, GRID_ORIGIN_Y, GRID_ROWS, GRID_COLS, CELL_SIZE,
    PANEL_X, PANEL_WIDTH, PANEL_ITEM_SIZE,
    PROP_PANEL_X, PROP_PANEL_Y, PROP_PANEL_WIDTH,
    PROP_LABEL_WIDTH, PROP_ROW_HEIGHT,
    COMP_LIST_Y_OFFSET, COMP_ROW_HEIGHT,
    TAG_ROW_HEIGHT,
)
from backpack_editor.ui.grid_renderer import GridRenderer
from backpack_editor.grid_model import PlacedItem
from backpack_editor.item import Item, SHAPE_FACTORIES
from backpack_editor.save_load import save_grid, load_grid

# Default save file path (relative to cwd)
_DEFAULT_SAVE = "backpack_save.json"


class Editor:
    """Top-level editor class that owns the pygame window and main loop."""

    def __init__(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption(WINDOW_TITLE)
        self.clock = pygame.time.Clock()

        # pygame_gui manager
        self.ui_manager = pygame_gui.UIManager(
            (WINDOW_WIDTH, WINDOW_HEIGHT),
        )

        # GridRenderer wraps a GridModel – rendering + logic in one handle
        self.grid = GridRenderer(rows=GRID_ROWS, cols=GRID_COLS)

        self._title_font = pygame.font.SysFont("monospace", TITLE_FONT_SIZE, bold=True)
        self._panel_font = pygame.font.SysFont("monospace", 14)
        self.running = True

        # --- Held item (the one following the cursor) ---
        self._held_item: Item | None = None

        # --- Currently selected placed item (for property panel) ---
        self._selected_placed: PlacedItem | None = None

        # --- Status label ---
        self._status_label = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(
                GRID_ORIGIN_X,
                GRID_ORIGIN_Y + GRID_ROWS * CELL_SIZE + 16,
                GRID_COLS * CELL_SIZE,
                28,
            ),
            text="Pick a shape from the panel on the right",
            manager=self.ui_manager,
        )

        # --- Build the item-palette buttons on the right panel ---
        self._shape_buttons: list[tuple[pygame_gui.elements.UIButton, str]] = []
        self._build_palette()

        # --- Property panel (below status bar) ---
        self._build_property_panel()

    # -----------------------------------------------------------------
    #  Palette (right panel)
    # -----------------------------------------------------------------

    def _build_palette(self) -> None:
        """Create one button per built-in shape in the right-side panel."""
        y = GRID_ORIGIN_Y
        for name in SHAPE_FACTORIES:
            btn = pygame_gui.elements.UIButton(
                relative_rect=pygame.Rect(PANEL_X, y, PANEL_WIDTH, 36),
                text=name,
                manager=self.ui_manager,
            )
            self._shape_buttons.append((btn, name))
            y += 44

        # --- File operation buttons (below the shape palette) ---
        y += 20  # spacer
        self._btn_save = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(PANEL_X, y, PANEL_WIDTH, 36),
            text="Save  (Ctrl+S)",
            manager=self.ui_manager,
        )
        y += 44
        self._btn_load = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(PANEL_X, y, PANEL_WIDTH, 36),
            text="Load  (Ctrl+O)",
            manager=self.ui_manager,
        )
        y += 44
        self._btn_clear = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(PANEL_X, y, PANEL_WIDTH, 36),
            text="Clear All",
            manager=self.ui_manager,
        )

    # -----------------------------------------------------------------
    #  Property panel (below status bar)
    # -----------------------------------------------------------------

    def _build_property_panel(self) -> None:
        """Create the property inspector widgets (initially hidden)."""
        x = PROP_PANEL_X
        y = PROP_PANEL_Y
        w = PROP_PANEL_WIDTH

        # Section title
        self._prop_title = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(x, y, w, PROP_ROW_HEIGHT),
            text="Properties",
            manager=self.ui_manager,
        )
        y += PROP_ROW_HEIGHT + 4

        # "Name:" label + text entry
        self._prop_name_label = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(x, y, PROP_LABEL_WIDTH, PROP_ROW_HEIGHT),
            text="Name:",
            manager=self.ui_manager,
        )
        entry_x = x + PROP_LABEL_WIDTH + 4
        entry_w = w - PROP_LABEL_WIDTH - 4 - 80  # leave room for Apply button
        self._prop_name_entry = pygame_gui.elements.UITextEntryLine(
            relative_rect=pygame.Rect(entry_x, y, entry_w, PROP_ROW_HEIGHT),
            manager=self.ui_manager,
        )
        # Apply button (to the right of the text entry)
        btn_x = entry_x + entry_w + 4
        self._btn_apply_name = pygame_gui.elements.UIButton(
            relative_rect=pygame.Rect(btn_x, y, 72, PROP_ROW_HEIGHT),
            text="Apply",
            manager=self.ui_manager,
        )
        y += PROP_ROW_HEIGHT + 8

        # "Tags:" label + read-only value
        self._tag_label = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(x, y, PROP_LABEL_WIDTH, TAG_ROW_HEIGHT),
            text="Tags:",
            manager=self.ui_manager,
        )
        self._tag_value = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(
                x + PROP_LABEL_WIDTH + 4, y,
                w - PROP_LABEL_WIDTH - 4, TAG_ROW_HEIGHT,
            ),
            text="",
            manager=self.ui_manager,
        )
        y += TAG_ROW_HEIGHT + COMP_LIST_Y_OFFSET - 8

        # "Components:" section header
        self._comp_header = pygame_gui.elements.UILabel(
            relative_rect=pygame.Rect(x, y, w, COMP_ROW_HEIGHT),
            text="Components:",
            manager=self.ui_manager,
        )
        y += COMP_ROW_HEIGHT + 2

        # Pre-allocate a pool of labels for component summaries.
        # We create up to _MAX_COMP_LABELS slots; excess components are
        # silently hidden (unlikely in practice).
        self._MAX_COMP_LABELS = 6
        self._comp_labels: list[pygame_gui.elements.UILabel] = []
        for _ in range(self._MAX_COMP_LABELS):
            lbl = pygame_gui.elements.UILabel(
                relative_rect=pygame.Rect(x + 12, y, w - 12, COMP_ROW_HEIGHT),
                text="",
                manager=self.ui_manager,
            )
            self._comp_labels.append(lbl)
            y += COMP_ROW_HEIGHT + 2

        # Start with the panel hidden
        self._set_property_panel_visible(False)

    def _set_property_panel_visible(self, visible: bool) -> None:
        """Show or hide every widget in the property panel."""
        for widget in (
            self._prop_title,
            self._prop_name_label,
            self._prop_name_entry,
            self._btn_apply_name,
            self._tag_label,
            self._tag_value,
            self._comp_header,
        ):
            if visible:
                widget.show()
            else:
                widget.hide()

        # Component labels – only show/hide the ones actually in use
        for lbl in self._comp_labels:
            if visible:
                # Individual visibility is managed by _populate_comp_labels
                pass
            else:
                lbl.hide()

    def _select_placed_item(self, placed: PlacedItem | None) -> None:
        """
        Select a placed item for inspection, or deselect (None).

        When an item is selected the property panel becomes visible and
        the name field is populated.
        """
        self._selected_placed = placed
        if placed is not None:
            self._prop_name_entry.set_text(placed.item.name)
            # Tags (read-only)
            if placed.item.tags:
                self._tag_value.set_text(
                    ", ".join(sorted(placed.item.tags))
                )
            else:
                self._tag_value.set_text("(none)")
            self._set_property_panel_visible(True)
            self._populate_comp_labels(placed.item.components)
        else:
            self._set_property_panel_visible(False)

    def _populate_comp_labels(
        self, components: list,
    ) -> None:
        """Fill the component label pool with summary strings."""
        for i, lbl in enumerate(self._comp_labels):
            if i < len(components):
                lbl.set_text(f"• {components[i].summary()}")
                lbl.show()
            else:
                lbl.set_text("")
                lbl.hide()

    def _apply_rename(self) -> None:
        """Read the name entry and apply it to the selected item."""
        if self._selected_placed is None:
            return
        new_name = self._prop_name_entry.get_text().strip()
        if not new_name:
            self._status_label.set_text("Name must not be empty")
            return
        try:
            self.grid.rename_item(self._selected_placed, new_name)
            self._status_label.set_text(
                f"Renamed to \"{new_name}\""
            )
        except ValueError as exc:
            self._status_label.set_text(str(exc))

    # -----------------------------------------------------------------
    #  Main loop
    # -----------------------------------------------------------------

    def run(self) -> None:
        """Enter the main event / draw loop."""
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            self._handle_events(dt)
            self._update(dt)
            self._draw()
        pygame.quit()

    # -----------------------------------------------------------------
    #  Event handling
    # -----------------------------------------------------------------

    def _handle_events(self, dt: float) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False

            # --- Keyboard ---
            elif event.type == pygame.KEYDOWN:
                self._on_key_down(event)

            # --- Mouse ---
            elif event.type == pygame.MOUSEBUTTONDOWN:
                self._on_mouse_down(event)

            # --- pygame_gui button presses ---
            elif event.type == pygame_gui.UI_BUTTON_PRESSED:
                self._on_ui_button(event)

            # --- Text entry confirmed (Enter key) ---
            elif event.type == pygame_gui.UI_TEXT_ENTRY_FINISHED:
                if event.ui_element is self._prop_name_entry:
                    self._apply_rename()

            # Let pygame_gui process every event as well
            self.ui_manager.process_events(event)

        self.ui_manager.update(dt)

    def _on_key_down(self, event: pygame.event.Event) -> None:
        """Handle keyboard shortcuts."""
        # Ignore keyboard shortcuts while the name entry has focus
        if self._prop_name_entry.is_focused:
            return

        mods = pygame.key.get_mods()
        ctrl = mods & pygame.KMOD_CTRL

        if ctrl and event.key == pygame.K_s:
            self._do_save()
        elif ctrl and event.key == pygame.K_o:
            self._do_load()
        elif event.key == pygame.K_r and self._held_item is not None:
            self._held_item.rotate_cw()
        elif event.key == pygame.K_ESCAPE:
            self._held_item = None
            self._select_placed_item(None)

    def _on_mouse_down(self, event: pygame.event.Event) -> None:
        """Handle mouse clicks on the grid area."""
        cell = self.grid.cell_at_pixel(*event.pos)
        if cell is None:
            return

        if event.button == 1:  # left click
            if self._held_item is not None:
                self._try_place(cell.row, cell.col)
            else:
                # Select the placed item under the cursor (or deselect)
                placed = self.grid.item_at(cell.row, cell.col)
                self._select_placed_item(placed)
        elif event.button == 3:  # right click – remove
            self._try_remove(cell.row, cell.col)

    def _on_ui_button(self, event: pygame.event.Event) -> None:
        """Handle palette and file-operation button clicks."""
        # Shape palette buttons
        for btn, name in self._shape_buttons:
            if event.ui_element is btn:
                factory = SHAPE_FACTORIES[name]
                self._held_item = factory()
                self._select_placed_item(None)  # deselect on new pick-up
                return

        # Property panel – Apply rename
        if event.ui_element is self._btn_apply_name:
            self._apply_rename()
            return

        # File operation buttons
        if event.ui_element is self._btn_save:
            self._do_save()
        elif event.ui_element is self._btn_load:
            self._do_load()
        elif event.ui_element is self._btn_clear:
            self.grid.clear()
            self._held_item = None
            self._select_placed_item(None)
            self._status_label.set_text("Grid cleared")

    # -----------------------------------------------------------------
    #  Place / Remove
    # -----------------------------------------------------------------

    def _try_place(self, row: int, col: int) -> None:
        """Attempt to place the held item at *(row, col)*."""
        if self._held_item is None:
            return
        if self.grid.can_place(self._held_item, row, col):
            self.grid.place_item(self._held_item, row, col)
            # After placing, pick up a fresh copy of the same shape
            # so the user can keep placing quickly.
            factory = SHAPE_FACTORIES.get(self._held_item.name)
            if factory is not None:
                new_item = factory()
                # Preserve current rotation
                for _ in range(self._held_item._rotation):
                    new_item.rotate_cw()
                self._held_item = new_item
            else:
                self._held_item = None

    def _try_remove(self, row: int, col: int) -> None:
        """Remove whatever item occupies *(row, col)*."""
        placed = self.grid.item_at(row, col)
        if placed is not None:
            # Deselect if the removed item was the selected one
            if placed is self._selected_placed:
                self._select_placed_item(None)
            self.grid.remove_item(placed)

    # -----------------------------------------------------------------
    #  Save / Load
    # -----------------------------------------------------------------

    def _do_save(self) -> None:
        """Save the current grid state to the default JSON file."""
        try:
            path = save_grid(self.grid.model, _DEFAULT_SAVE)
            self._status_label.set_text(f"Saved to {path}")
        except Exception as exc:  # noqa: BLE001
            self._status_label.set_text(f"Save failed: {exc}")

    def _do_load(self) -> None:
        """Load grid state from the default JSON file."""
        try:
            load_grid(self.grid.model, _DEFAULT_SAVE)
            self._held_item = None
            self._select_placed_item(None)
            self._status_label.set_text(f"Loaded from {_DEFAULT_SAVE}")
        except FileNotFoundError:
            self._status_label.set_text(f"No save file found ({_DEFAULT_SAVE})")
        except Exception as exc:  # noqa: BLE001
            self._status_label.set_text(f"Load failed: {exc}")

    # -----------------------------------------------------------------
    #  Logic update
    # -----------------------------------------------------------------

    def _update(self, dt: float) -> None:  # noqa: ARG002
        mouse_pos = pygame.mouse.get_pos()
        cell = self.grid.cell_at_pixel(*mouse_pos)

        if self._held_item is not None:
            if cell is not None:
                can = self.grid.can_place(self._held_item, cell.row, cell.col)
                ok_str = "OK" if can else "BLOCKED"
                self._status_label.set_text(
                    f"Placing {self._held_item.name} "
                    f"rot={self._held_item.rotation}\u00b0  \u2192  "
                    f"({cell.row},{cell.col}) [{ok_str}]   "
                    f"[R] rotate  [LClick] place  [RClick] remove  [Esc] cancel"
                )
            else:
                self._status_label.set_text(
                    f"Holding {self._held_item.name} "
                    f"rot={self._held_item.rotation}\u00b0  \u2013  move to grid"
                )
        elif self._selected_placed is not None:
            sel = self._selected_placed
            self._status_label.set_text(
                f"Selected: {sel.item.name}  "
                f"rot={sel.item.rotation}\u00b0  "
                f"anchor=({sel.anchor_row},{sel.anchor_col})  "
                f"[RClick] remove  [Esc] deselect"
            )
        elif cell is not None:
            placed = self.grid.item_at(cell.row, cell.col)
            if placed is not None:
                self._status_label.set_text(
                    f"Cell ({cell.row},{cell.col})  |  "
                    f"Item: {placed.item.name}  rot={placed.item.rotation}\u00b0  "
                    f"[LClick] select  [RClick] remove"
                )
            else:
                self._status_label.set_text(
                    f"Cell ({cell.row},{cell.col})  |  (empty)"
                )
        else:
            self._status_label.set_text(
                "Pick a shape from the panel on the right"
            )

    # -----------------------------------------------------------------
    #  Drawing
    # -----------------------------------------------------------------

    def _draw(self) -> None:
        self.screen.fill(COLOR_BG)

        # Title
        title_surf = self._title_font.render(
            "Backpack Editor", True, COLOR_TITLE_TEXT,
        )
        self.screen.blit(title_surf, (GRID_ORIGIN_X, 20))

        # Compute preview anchor
        mouse_pos = pygame.mouse.get_pos()
        preview_item = None
        preview_anchor = None
        if self._held_item is not None:
            cell = self.grid.cell_at_pixel(*mouse_pos)
            if cell is not None:
                preview_item = self._held_item
                preview_anchor = (cell.row, cell.col)

        # Grid (with optional preview overlay)
        self.grid.draw(self.screen, mouse_pos, preview_item, preview_anchor)

        # Selection highlight (yellow border around the selected item)
        if self._selected_placed is not None:
            self.grid.draw_selection(self.screen, self._selected_placed)

        # Right-panel header
        panel_title = self._title_font.render("Shapes", True, COLOR_TITLE_TEXT)
        self.screen.blit(panel_title, (PANEL_X, 20))

        # Draw small shape thumbnails next to each button
        self._draw_palette_thumbnails()

        # pygame_gui overlay (buttons, labels)
        self.ui_manager.draw_ui(self.screen)

        pygame.display.flip()

    def _draw_palette_thumbnails(self) -> None:
        """Draw a tiny preview of each shape next to its button."""
        sz = PANEL_ITEM_SIZE
        for btn, name in self._shape_buttons:
            factory = SHAPE_FACTORIES[name]
            item = factory()
            # Position the thumbnail to the right of the button text area
            base_x = btn.relative_rect.right - 80
            base_y = btn.relative_rect.y + 4
            for dr, dc in item.offsets:
                rect = pygame.Rect(base_x + dc * sz, base_y + dr * sz, sz, sz)
                self.screen.fill(item.color, rect)
                pygame.draw.rect(self.screen, (255, 255, 255), rect, 1)
