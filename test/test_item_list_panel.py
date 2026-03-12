#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for ``backpack_editor.ui.item_list_panel.ItemListPanel``.

These tests initialise a headless pygame + pygame_gui environment and
exercise the panel's build / rebuild / callback / preview logic.
"""

from __future__ import annotations

import pytest
import pygame
import pygame_gui

from backpack_editor.item_loader import ItemTemplate
from backpack_editor.ui.item_list_panel import ItemListPanel


# ====================================================================
#  Fixtures
# ====================================================================

@pytest.fixture(autouse=True)
def _init_pygame():
    """Initialise and tear down pygame for every test."""
    pygame.init()
    screen = pygame.display.set_mode((800, 600))
    yield screen
    pygame.quit()


@pytest.fixture()
def manager():
    """Provide a fresh UIManager."""
    return pygame_gui.UIManager((800, 600))


def _make_template(
    tmpl_id: str = "sword",
    name: str = "Sword",
    *,
    shape: list[tuple[int, int]] | None = None,
    color: tuple[int, int, int] = (200, 60, 60),
) -> tuple[str, ItemTemplate]:
    """Create a minimal ItemTemplate for testing."""
    if shape is None:
        shape = [(0, 0), (1, 0)]
    tmpl = ItemTemplate(
        id=tmpl_id,
        name=name,
        description="",
        shape=shape,
        color=color,
    )
    return tmpl_id, tmpl


def _two_templates() -> dict[str, ItemTemplate]:
    """Return a dict with two templates for testing."""
    templates: dict[str, ItemTemplate] = {}
    for tid, tmpl in [
        _make_template("sword", "Sword", color=(200, 60, 60)),
        _make_template("shield", "Shield", shape=[(0, 0), (0, 1), (1, 0), (1, 1)], color=(60, 60, 200)),
    ]:
        templates[tid] = tmpl
    return templates


# ====================================================================
#  Construction
# ====================================================================

class TestConstruction:
    """Panel construction and initial state."""

    def test_buttons_created_for_each_template(self, manager):
        templates = _two_templates()
        panel = ItemListPanel(manager, templates)
        assert len(panel.buttons) == 2

    def test_button_texts_contain_names(self, manager):
        templates = _two_templates()
        panel = ItemListPanel(manager, templates)
        texts = [btn.text for btn, _ in panel.buttons]
        assert any("Sword" in t for t in texts)
        assert any("Shield" in t for t in texts)

    def test_template_ids_match(self, manager):
        templates = _two_templates()
        panel = ItemListPanel(manager, templates)
        ids = [tid for _, tid in panel.buttons]
        assert set(ids) == {"sword", "shield"}

    def test_empty_templates(self, manager):
        panel = ItemListPanel(manager, {})
        assert len(panel.buttons) == 0

    def test_templates_property_returns_copy(self, manager):
        templates = _two_templates()
        panel = ItemListPanel(manager, templates)
        copy = panel.templates
        copy["new_item"] = templates["sword"]
        # The panel's internal dict should not change
        assert "new_item" not in panel.templates


# ====================================================================
#  Rebuild
# ====================================================================

class TestRebuild:
    """Rebuild replaces old buttons with new ones."""

    def test_rebuild_replaces_buttons(self, manager):
        templates = _two_templates()
        panel = ItemListPanel(manager, templates)
        assert len(panel.buttons) == 2

        # Rebuild with one template
        single = {"sword": templates["sword"]}
        panel.rebuild(single)
        assert len(panel.buttons) == 1

    def test_rebuild_kills_old_buttons(self, manager):
        templates = _two_templates()
        panel = ItemListPanel(manager, templates)
        old_buttons = [btn for btn, _ in panel.buttons]

        panel.rebuild(_two_templates())
        # Old button objects should no longer be alive
        for old_btn in old_buttons:
            assert not old_btn.alive()

    def test_rebuild_with_empty(self, manager):
        templates = _two_templates()
        panel = ItemListPanel(manager, templates)
        panel.rebuild({})
        assert len(panel.buttons) == 0

    def test_rebuild_updates_templates(self, manager):
        templates = _two_templates()
        panel = ItemListPanel(manager, templates)

        new_templates = {"axe": _make_template("axe", "Axe")[1]}
        panel.rebuild(new_templates)
        assert "axe" in panel.templates
        assert "sword" not in panel.templates


# ====================================================================
#  Callback (on_item_picked)
# ====================================================================

class TestCallback:
    """The callback fires when a matching button event is handled."""

    def test_handle_button_fires_callback(self, manager):
        templates = _two_templates()
        picked: list[tuple[str, str]] = []

        def on_pick(tmpl_id: str, tmpl: ItemTemplate) -> None:
            picked.append((tmpl_id, tmpl.name))

        panel = ItemListPanel(manager, templates, on_item_picked=on_pick)

        # Simulate clicking the first button
        first_btn, first_id = panel.buttons[0]
        assert panel.handle_button_event(first_btn) is True
        assert len(picked) == 1
        assert picked[0][0] == first_id

    def test_handle_unknown_element_returns_false(self, manager):
        templates = _two_templates()
        panel = ItemListPanel(manager, templates)
        fake_element = object()
        assert panel.handle_button_event(fake_element) is False

    def test_handle_button_without_callback(self, manager):
        """No crash when on_item_picked is None."""
        templates = _two_templates()
        panel = ItemListPanel(manager, templates, on_item_picked=None)
        first_btn, _ = panel.buttons[0]
        assert panel.handle_button_event(first_btn) is True

    def test_handle_after_rebuild(self, manager):
        """After rebuild, only new buttons are recognized."""
        templates = _two_templates()
        picked: list[str] = []

        def on_pick(tmpl_id: str, tmpl: ItemTemplate) -> None:
            picked.append(tmpl_id)

        panel = ItemListPanel(manager, templates, on_item_picked=on_pick)
        old_btn = panel.buttons[0][0]

        # Rebuild with different templates
        panel.rebuild({"axe": _make_template("axe", "Axe")[1]})

        # Old button should no longer be recognized
        assert panel.handle_button_event(old_btn) is False

        # New button should work
        new_btn, _ = panel.buttons[0]
        assert panel.handle_button_event(new_btn) is True
        assert picked == ["axe"]


# ====================================================================
#  Draw previews (smoke test — just ensure no crash)
# ====================================================================

class TestDrawPreviews:
    """draw_previews should not crash."""

    def test_draw_previews_no_crash(self, manager, _init_pygame):
        templates = _two_templates()
        panel = ItemListPanel(manager, templates)
        panel.draw_previews(_init_pygame)

    def test_draw_previews_empty_panel(self, manager, _init_pygame):
        panel = ItemListPanel(manager, {})
        panel.draw_previews(_init_pygame)  # no crash

    def test_draw_previews_after_rebuild(self, manager, _init_pygame):
        templates = _two_templates()
        panel = ItemListPanel(manager, templates)
        panel.rebuild({"sword": templates["sword"]})
        panel.draw_previews(_init_pygame)
