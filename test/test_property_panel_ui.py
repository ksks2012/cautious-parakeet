#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for ``backpack_editor.ui.property_panel.PropertyPanel``.

These tests initialise a headless pygame + pygame_gui environment and
exercise the panel's selection, editing, callbacks, and visibility logic.
"""

from __future__ import annotations

import pytest
import pygame
import pygame_gui

from backpack_editor.item import Item
from backpack_editor.component import DamageComponent, HealComponent
from backpack_editor.ui.property_panel import PropertyPanel, MAX_COMP_LABELS


# ====================================================================
#  Fixtures
# ====================================================================

@pytest.fixture(autouse=True)
def _init_pygame():
    """Initialise and tear down pygame for every test."""
    pygame.init()
    screen = pygame.display.set_mode((1100, 1000))
    yield screen
    pygame.quit()


@pytest.fixture()
def manager():
    return pygame_gui.UIManager((1100, 1000))


def _make_item(**kwargs) -> Item:
    """Quick item factory with sensible defaults."""
    defaults = dict(
        name="Test Item",
        offsets=[(0, 0), (1, 0)],
        color=(200, 50, 50),
    )
    defaults.update(kwargs)
    return Item(**defaults)


# ====================================================================
#  Construction
# ====================================================================

class TestConstruction:
    """Panel construction and initial state."""

    def test_initially_hidden(self, manager):
        panel = PropertyPanel(manager)
        assert panel.item is None

    def test_text_entries_returned(self, manager):
        panel = PropertyPanel(manager)
        assert len(panel.text_entries) == 4

    def test_error_label_exists(self, manager):
        panel = PropertyPanel(manager)
        assert panel.error_label is not None


# ====================================================================
#  Select item
# ====================================================================

class TestSelectItem:
    """select_item populates fields and toggles visibility."""

    def test_select_populates_name(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item(name="Sword")
        panel.select_item(item)
        assert panel.item is item
        assert panel.text_entries[0].get_text() == "Sword"

    def test_select_populates_color(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item(color=(100, 200, 50))
        panel.select_item(item)
        assert "100" in panel.text_entries[1].get_text()
        assert "200" in panel.text_entries[1].get_text()
        assert "50" in panel.text_entries[1].get_text()

    def test_select_populates_tags(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item(tags={"weapon", "metal"})
        panel.select_item(item)
        tag_text = panel.text_entries[2].get_text()
        assert "metal" in tag_text
        assert "weapon" in tag_text

    def test_select_empty_tags(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item()
        panel.select_item(item)
        assert panel.text_entries[2].get_text() == ""

    def test_select_populates_shape(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item(offsets=[(0, 0), (1, 0), (2, 0)])
        panel.select_item(item)
        shape_text = panel.text_entries[3].get_text()
        assert "0,0" in shape_text
        assert "1,0" in shape_text
        assert "2,0" in shape_text

    def test_deselect_clears_item(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item()
        panel.select_item(item)
        panel.select_item(None)
        assert panel.item is None

    def test_select_clears_error(self, manager):
        panel = PropertyPanel(manager)
        panel.show_error("some error")
        item = _make_item()
        panel.select_item(item)
        assert panel.error_label.text == ""


# ====================================================================
#  Apply color (direct mutation, no callback needed)
# ====================================================================

class TestApplyColor:
    """Color edits mutate the item directly."""

    def test_valid_color(self, manager):
        statuses: list[tuple[str, bool]] = []
        panel = PropertyPanel(
            manager, on_status=lambda m, e: statuses.append((m, e))
        )
        item = _make_item()
        panel.select_item(item)
        panel.text_entries[1].set_text("100, 200, 50")
        panel._apply_color()
        assert item.color == (100, 200, 50)
        assert statuses[-1][1] is False  # success, not error

    def test_invalid_color(self, manager):
        statuses: list[tuple[str, bool]] = []
        panel = PropertyPanel(
            manager, on_status=lambda m, e: statuses.append((m, e))
        )
        item = _make_item()
        panel.select_item(item)
        original = item.color
        panel.text_entries[1].set_text("bad")
        panel._apply_color()
        assert item.color == original  # unchanged
        assert statuses[-1][1] is True  # error

    def test_no_item_is_noop(self, manager):
        panel = PropertyPanel(manager)
        panel._apply_color()  # should not crash


# ====================================================================
#  Apply tags
# ====================================================================

class TestApplyTags:
    def test_set_tags(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item()
        panel.select_item(item)
        panel.text_entries[2].set_text("weapon, metal")
        panel._apply_tags()
        assert item.tags == {"weapon", "metal"}

    def test_clear_tags(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item(tags={"old"})
        panel.select_item(item)
        panel.text_entries[2].set_text("")
        panel._apply_tags()
        assert item.tags == set()


# ====================================================================
#  Apply rename (via callback)
# ====================================================================

class TestApplyRename:
    def test_rename_via_callback(self, manager):
        def do_rename(name: str) -> tuple[bool, str]:
            return (True, f'Renamed to "{name}"')

        panel = PropertyPanel(manager, on_rename=do_rename)
        item = _make_item(name="Old")
        panel.select_item(item)
        panel.text_entries[0].set_text("New Name")
        panel._apply_rename()
        assert panel.error_label.text == ""

    def test_rename_callback_failure(self, manager):
        def do_rename(name: str) -> tuple[bool, str]:
            return (False, "Name collision")

        panel = PropertyPanel(manager, on_rename=do_rename)
        item = _make_item()
        panel.select_item(item)
        panel.text_entries[0].set_text("Duplicate")
        panel._apply_rename()
        assert "collision" in panel.error_label.text.lower()

    def test_rename_empty_rejected(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item()
        panel.select_item(item)
        panel.text_entries[0].set_text("   ")
        panel._apply_rename()
        assert "empty" in panel.error_label.text.lower()

    def test_rename_without_callback_falls_back(self, manager):
        """Without callback, rename mutates the item directly."""
        panel = PropertyPanel(manager)
        item = _make_item(name="Old")
        panel.select_item(item)
        panel.text_entries[0].set_text("Direct")
        panel._apply_rename()
        assert item.name == "Direct"


# ====================================================================
#  Apply shape (via callback)
# ====================================================================

class TestApplyShape:
    def test_shape_via_callback(self, manager):
        def do_shape(offsets):
            return (True, "Shape updated")

        panel = PropertyPanel(manager, on_shape_changed=do_shape)
        item = _make_item()
        panel.select_item(item)
        panel.text_entries[3].set_text("0,0  1,0  2,0")
        panel._apply_shape()
        assert panel.error_label.text == ""

    def test_shape_callback_failure(self, manager):
        def do_shape(offsets):
            return (False, "Doesn't fit")

        panel = PropertyPanel(manager, on_shape_changed=do_shape)
        item = _make_item()
        panel.select_item(item)
        panel.text_entries[3].set_text("0,0  1,0  2,0")
        panel._apply_shape()
        assert "fit" in panel.error_label.text.lower()

    def test_shape_invalid_text(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item()
        panel.select_item(item)
        panel.text_entries[3].set_text("bad")
        panel._apply_shape()
        assert "invalid" in panel.error_label.text.lower()

    def test_shape_missing_anchor(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item()
        panel.select_item(item)
        panel.text_entries[3].set_text("1,1  2,1")
        panel._apply_shape()
        assert "anchor" in panel.error_label.text.lower()

    def test_shape_without_callback_applies_directly(self, manager):
        """Without callback, shape mutates the item directly."""
        panel = PropertyPanel(manager)
        item = _make_item(offsets=[(0, 0)])
        panel.select_item(item)
        panel.text_entries[3].set_text("0,0  1,0  2,0")
        panel._apply_shape()
        assert item._base_offsets == [(0, 0), (1, 0), (2, 0)]


# ====================================================================
#  Components
# ====================================================================

class TestComponents:
    def test_add_component(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item()
        panel.select_item(item)
        panel._add_component()
        assert len(item.components) == 1
        assert isinstance(item.components[0], DamageComponent)

    def test_add_component_max_limit(self, manager):
        comps = [DamageComponent(amount=i) for i in range(MAX_COMP_LABELS)]
        panel = PropertyPanel(manager)
        item = _make_item(components=comps)
        panel.select_item(item)
        panel._add_component()
        assert len(item.components) == MAX_COMP_LABELS  # not increased

    def test_delete_component(self, manager):
        comps = [DamageComponent(amount=5), HealComponent(amount=3)]
        panel = PropertyPanel(manager)
        item = _make_item(components=comps)
        panel.select_item(item)
        panel._delete_component(0)
        assert len(item.components) == 1
        assert isinstance(item.components[0], HealComponent)

    def test_delete_out_of_range(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item(components=[DamageComponent(amount=1)])
        panel.select_item(item)
        panel._delete_component(99)  # should not crash
        assert len(item.components) == 1


# ====================================================================
#  handle_button_event dispatch
# ====================================================================

class TestHandleButtonEvent:
    def test_unknown_element_returns_false(self, manager):
        panel = PropertyPanel(manager)
        assert panel.handle_button_event(object()) is False

    def test_apply_name_returns_true(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item()
        panel.select_item(item)
        assert panel.handle_button_event(panel._btn_apply_name) is True

    def test_save_yaml_fires_callback(self, manager):
        called = []
        panel = PropertyPanel(
            manager, on_save_yaml=lambda: called.append(True)
        )
        item = _make_item()
        panel.select_item(item)
        panel.handle_button_event(panel._btn_save_yaml)
        assert called == [True]

    def test_add_comp_returns_true(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item()
        panel.select_item(item)
        assert panel.handle_button_event(panel._btn_add_comp) is True

    def test_del_comp_returns_true(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item(components=[DamageComponent(amount=1)])
        panel.select_item(item)
        assert panel.handle_button_event(panel._comp_del_btns[0]) is True


# ====================================================================
#  handle_text_entry_finished dispatch
# ====================================================================

class TestHandleTextEntryFinished:
    def test_name_entry(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item()
        panel.select_item(item)
        assert panel.handle_text_entry_finished(panel._name_entry) is True

    def test_color_entry(self, manager):
        panel = PropertyPanel(manager)
        item = _make_item()
        panel.select_item(item)
        assert panel.handle_text_entry_finished(panel._color_entry) is True

    def test_unknown_returns_false(self, manager):
        panel = PropertyPanel(manager)
        assert panel.handle_text_entry_finished(object()) is False


# ====================================================================
#  draw_swatch smoke test
# ====================================================================

class TestDrawSwatch:
    def test_no_crash_with_item(self, manager, _init_pygame):
        panel = PropertyPanel(manager)
        item = _make_item(color=(255, 0, 0))
        panel.select_item(item)
        panel.draw_swatch(_init_pygame)

    def test_no_crash_without_item(self, manager, _init_pygame):
        panel = PropertyPanel(manager)
        panel.draw_swatch(_init_pygame)  # item is None


# ====================================================================
#  Status helpers
# ====================================================================

class TestStatusHelpers:
    def test_show_error_sets_label(self, manager):
        panel = PropertyPanel(manager)
        panel.show_error("bad stuff")
        assert panel.error_label.text == "bad stuff"

    def test_show_success_clears_label(self, manager):
        panel = PropertyPanel(manager)
        panel.show_error("old error")
        panel.show_success("all good")
        assert panel.error_label.text == ""

    def test_on_status_callback_error(self, manager):
        statuses: list[tuple[str, bool]] = []
        panel = PropertyPanel(
            manager, on_status=lambda m, e: statuses.append((m, e))
        )
        panel.show_error("oops")
        assert statuses == [("oops", True)]

    def test_on_status_callback_success(self, manager):
        statuses: list[tuple[str, bool]] = []
        panel = PropertyPanel(
            manager, on_status=lambda m, e: statuses.append((m, e))
        )
        panel.show_success("done")
        assert statuses == [("done", False)]
