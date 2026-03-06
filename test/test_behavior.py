#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Tests for the behavior registry and behavior binding during item creation.
"""

import textwrap
import pytest
from pathlib import Path

from backpack_editor.component import (
    behavior_registry,
    bind_behavior,
    DamageComponent,
    BuffComponent,
    TriggerComponent,
    _BehaviorRegistry,
)
from backpack_editor.item_loader import (
    ItemTemplate,
    load_item_template,
    load_item_templates,
    _validate_and_parse,
    ItemDefinitionError,
)


# =================================================================
#  Helpers
# =================================================================

def _write_yaml(tmp_path: Path, filename: str, content: str) -> Path:
    p = tmp_path / filename
    p.write_text(textwrap.dedent(content), encoding="utf-8")
    return p


def _make_items_dir(tmp_path: Path, *yamls: tuple[str, str]) -> Path:
    """Create a temp items dir with named YAML files."""
    d = tmp_path / "items"
    d.mkdir()
    for name, content in yamls:
        (d / name).write_text(textwrap.dedent(content), encoding="utf-8")
    return d


# =================================================================
#  BehaviorRegistry basics
# =================================================================

class TestBehaviorRegistry:
    def test_builtin_behaviors_registered(self):
        assert "double_damage" in behavior_registry
        assert "heal_on_adjacent" in behavior_registry
        assert "amplify_buff" in behavior_registry

    def test_registered_names(self):
        names = behavior_registry.registered_names
        assert isinstance(names, list)
        assert "double_damage" in names

    def test_get_returns_callable(self):
        fn = behavior_registry.get("double_damage")
        assert callable(fn)

    def test_get_unknown_raises(self):
        with pytest.raises(KeyError):
            behavior_registry.get("nonexistent_behavior")

    def test_contains(self):
        assert "double_damage" in behavior_registry
        assert "nonexistent" not in behavior_registry

    def test_duplicate_registration_raises(self):
        reg = _BehaviorRegistry()

        @reg.register("test_beh")
        def first(item, neighbors):
            pass

        with pytest.raises(ValueError, match="Duplicate"):
            @reg.register("test_beh")
            def second(item, neighbors):
                pass


# =================================================================
#  bind_behavior
# =================================================================

class TestBindBehavior:
    def test_bind_known_behavior(self):
        comp = DamageComponent(amount=5)
        bind_behavior(comp, "double_damage")
        assert hasattr(comp, "behavior")
        assert callable(comp.behavior)

    def test_bind_unknown_behavior_no_crash(self):
        """Unknown behavior should log a warning but NOT raise."""
        comp = DamageComponent(amount=5)
        bind_behavior(comp, "totally_fake_behavior")
        assert not hasattr(comp, "behavior")

    def test_bind_sets_correct_function(self):
        comp = BuffComponent(stat="armor", value=3)
        bind_behavior(comp, "amplify_buff")
        expected_fn = behavior_registry.get("amplify_buff")
        assert comp.behavior is expected_fn


# =================================================================
#  Behavior binding via YAML → ItemTemplate.create()
# =================================================================

class TestBehaviorInYaml:
    def test_yaml_behavior_field_binds(self, tmp_path: Path):
        p = _write_yaml(tmp_path, "rune.yaml", """\
            id: rune
            name: Rune
            shape:
              - [0, 0]
            color: [180, 80, 220]
            components:
              - type: trigger
                event: on_adjacent
                effect: double_damage
                behavior: double_damage
                required_tags: [weapon]
        """)
        tmpl = load_item_template(p)
        item = tmpl.create()

        assert len(item.components) == 1
        trig = item.components[0]
        assert isinstance(trig, TriggerComponent)
        assert hasattr(trig, "behavior")
        assert callable(trig.behavior)

    def test_yaml_without_behavior_no_attr(self, tmp_path: Path):
        p = _write_yaml(tmp_path, "sword.yaml", """\
            id: sword
            name: Sword
            shape:
              - [0, 0]
              - [1, 0]
            color: [200, 50, 50]
            components:
              - type: damage
                amount: 4
        """)
        tmpl = load_item_template(p)
        item = tmpl.create()

        comp = item.components[0]
        assert not hasattr(comp, "behavior")

    def test_yaml_unknown_behavior_no_crash(self, tmp_path: Path):
        p = _write_yaml(tmp_path, "weird.yaml", """\
            id: weird
            name: Weird
            shape:
              - [0, 0]
            color: [100, 100, 100]
            components:
              - type: damage
                amount: 1
                behavior: nonexistent_action
        """)
        tmpl = load_item_template(p)
        # Should NOT raise
        item = tmpl.create()
        assert not hasattr(item.components[0], "behavior")

    def test_default_t_shape_has_behavior(self):
        """The bundled t_shape.yaml now includes behavior: double_damage."""
        templates = load_item_templates()
        item = templates["t_shape"].create()
        trig = item.components[0]
        assert isinstance(trig, TriggerComponent)
        assert hasattr(trig, "behavior")
        assert callable(trig.behavior)


# =================================================================
#  double_damage behavior logic
# =================================================================

class TestDoubleDamageBehavior:
    def test_doubles_neighbor_damage(self):
        from backpack_editor.component import double_damage
        from backpack_editor.item import Item

        # Create a "neighbor" item with DamageComponent
        neighbor = Item(
            name="Sword",
            offsets=[(0, 0)],
            color=(200, 50, 50),
            components=[DamageComponent(amount=5)],
            tags={"weapon"},
        )
        trigger_item = Item(
            name="Rune",
            offsets=[(0, 0)],
            color=(180, 80, 220),
        )

        double_damage(trigger_item, [neighbor])
        assert neighbor.components[0].amount == 10

    def test_does_not_affect_non_damage(self):
        from backpack_editor.component import double_damage
        from backpack_editor.item import Item

        neighbor = Item(
            name="Shield",
            offsets=[(0, 0)],
            color=(50, 50, 200),
            components=[BuffComponent(stat="armor", value=3)],
        )

        double_damage(None, [neighbor])
        # Buff value should be unchanged
        assert neighbor.components[0].value == 3


# =================================================================
#  Fault-tolerant batch loading (strict=False)
# =================================================================

class TestFaultTolerantLoading:
    def test_strict_false_skips_bad_files(self, tmp_path: Path):
        d = tmp_path / "items"
        d.mkdir()
        # One good file
        (d / "good.yaml").write_text(
            "id: good\nshape: [[0,0]]\ncolor: [0,255,0]\n"
        )
        # One bad file (missing shape)
        (d / "bad.yaml").write_text(
            "id: bad\ncolor: [255,0,0]\n"
        )
        result = load_item_templates(d, strict=False)
        assert len(result) == 1
        assert "good" in result

    def test_strict_true_raises_on_bad_file(self, tmp_path: Path):
        d = tmp_path / "items"
        d.mkdir()
        (d / "bad.yaml").write_text("id: bad\ncolor: [255,0,0]\n")
        with pytest.raises(ItemDefinitionError):
            load_item_templates(d, strict=True)

    def test_strict_false_skips_duplicate_ids(self, tmp_path: Path):
        d = tmp_path / "items"
        d.mkdir()
        (d / "a.yaml").write_text(
            "id: dup\nshape: [[0,0]]\ncolor: [0,0,255]\n"
        )
        (d / "b.yaml").write_text(
            "id: dup\nshape: [[0,0],[1,0]]\ncolor: [255,0,0]\n"
        )
        result = load_item_templates(d, strict=False)
        # First one wins, second is skipped
        assert len(result) == 1
        assert "dup" in result

    def test_strict_false_with_all_bad(self, tmp_path: Path):
        d = tmp_path / "items"
        d.mkdir()
        (d / "bad1.yaml").write_text("not_a_mapping\n")
        (d / "bad2.yaml").write_text("id: x\ncolor: [0,0]\n")
        result = load_item_templates(d, strict=False)
        assert len(result) == 0

    def test_strict_false_mixed_good_and_bad(self, tmp_path: Path):
        d = tmp_path / "items"
        d.mkdir()
        (d / "01_ok.yaml").write_text(
            "id: alpha\nshape: [[0,0]]\ncolor: [100,100,100]\n"
        )
        (d / "02_bad.yaml").write_text("- list not mapping\n")
        (d / "03_ok.yaml").write_text(
            "id: beta\nshape: [[0,0],[0,1]]\ncolor: [200,200,200]\n"
        )
        result = load_item_templates(d, strict=False)
        assert len(result) == 2
        assert "alpha" in result
        assert "beta" in result
