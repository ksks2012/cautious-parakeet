#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Component system for Items.

Each Item owns a ``components: list[Component]`` that describes
its gameplay behaviour (damage, healing, triggers, buffs, etc.).

Design goals
------------
* Keep ``Item`` as a *spatial* object; all game-play stats live in
  components.
* Every component has a ``type_id`` string used for serialisation.
* A global ``ComponentRegistry`` maps ``type_id`` → class so that
  ``from_dict`` can reconstruct the correct subclass.
* Adding a new theme (kitchen, sci-fi, wasteland) only requires
  registering new component subclasses — no changes to ``Item``.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


# =====================================================================
#  Registry
# =====================================================================

class _ComponentRegistry:
    """Singleton mapping *type_id* → Component subclass."""

    def __init__(self) -> None:
        self._map: dict[str, type["Component"]] = {}

    def register(self, cls: type["Component"]) -> type["Component"]:
        """
        Register a Component subclass.  Can be used as a decorator::

            @component_registry.register
            class MyComponent(Component):
                type_id = "my_component"
                ...
        """
        tid = cls.type_id  # type: ignore[attr-defined]
        if tid in self._map:
            raise ValueError(
                f"Duplicate type_id {tid!r}: "
                f"{self._map[tid].__name__} vs {cls.__name__}"
            )
        self._map[tid] = cls
        return cls

    def get(self, type_id: str) -> type["Component"]:
        """Look up a class by *type_id*, raising ``KeyError`` on miss."""
        return self._map[type_id]

    def __contains__(self, type_id: str) -> bool:
        return type_id in self._map

    @property
    def registered_ids(self) -> list[str]:
        """Return all known type_ids (sorted for deterministic order)."""
        return sorted(self._map.keys())


# Module-level singleton
component_registry = _ComponentRegistry()


# =====================================================================
#  Abstract base
# =====================================================================

class Component(ABC):
    """
    Abstract base for all components.

    Subclasses **must** define:
      - ``type_id: str`` — unique key used in JSON serialisation.
      - ``to_dict()`` / ``from_dict()`` — round-trip serialisation.
      - ``summary()`` — one-line human-readable description
        (shown in the property panel).
    """

    type_id: str  # to be overridden by subclasses

    @abstractmethod
    def to_dict(self) -> dict[str, Any]:
        """Serialise component state to a JSON-friendly dict."""

    @classmethod
    @abstractmethod
    def from_dict(cls, data: dict[str, Any]) -> "Component":
        """Reconstruct a component from a serialised dict."""

    @abstractmethod
    def summary(self) -> str:
        """One-line description for the property panel."""

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} {self.summary()}>"


# =====================================================================
#  Helper – top-level deserialisation dispatcher
# =====================================================================

def component_from_dict(data: dict[str, Any]) -> Component:
    """
    Reconstruct a Component from a dict that contains ``"type"``
    (matching a registered ``type_id``).

    Raises ``KeyError`` if the type_id is unknown.
    """
    tid = data["type"]
    cls = component_registry.get(tid)
    return cls.from_dict(data)


# =====================================================================
#  Built-in components
# =====================================================================

@component_registry.register
class DamageComponent(Component):
    """Flat damage value attached to an item."""

    type_id = "damage"

    def __init__(self, amount: int = 1) -> None:
        self.amount = amount

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.type_id, "amount": self.amount}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DamageComponent":
        return cls(amount=data.get("amount", 1))

    def summary(self) -> str:
        return f"Damage +{self.amount}"


@component_registry.register
class HealComponent(Component):
    """Healing value attached to an item."""

    type_id = "heal"

    def __init__(self, amount: int = 1) -> None:
        self.amount = amount

    def to_dict(self) -> dict[str, Any]:
        return {"type": self.type_id, "amount": self.amount}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "HealComponent":
        return cls(amount=data.get("amount", 1))

    def summary(self) -> str:
        return f"Heal +{self.amount}"


@component_registry.register
class TriggerComponent(Component):
    """
    Trigger that fires when an adjacent item meets a condition.

    Parameters
    ----------
    event : str
        The event that activates this trigger (e.g. "on_adjacent",
        "on_place", "on_remove").
    effect : str
        A short description or identifier of the effect applied
        when the trigger fires.
    required_tags : set of str, optional
        If non-empty, the trigger only fires when the *other* item
        has **all** of these tags.  An empty set means "no restriction".
    """

    type_id = "trigger"

    def __init__(
        self,
        event: str = "on_adjacent",
        effect: str = "none",
        required_tags: set[str] | None = None,
    ) -> None:
        self.event = event
        self.effect = effect
        self.required_tags: set[str] = set(required_tags) if required_tags else set()

    def matches(self, other_tags: set[str]) -> bool:
        """
        Return *True* if *other_tags* satisfy this trigger's requirement.

        When ``required_tags`` is empty the trigger matches any item.
        """
        if not self.required_tags:
            return True
        return self.required_tags <= other_tags

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type_id,
            "event": self.event,
            "effect": self.effect,
            "required_tags": sorted(self.required_tags),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TriggerComponent":
        return cls(
            event=data.get("event", "on_adjacent"),
            effect=data.get("effect", "none"),
            required_tags=set(data.get("required_tags", [])),
        )

    def summary(self) -> str:
        tag_str = ""
        if self.required_tags:
            tag_str = f" (needs {','.join(sorted(self.required_tags))})"
        return f"Trigger [{self.event}] → {self.effect}{tag_str}"


@component_registry.register
class BuffComponent(Component):
    """
    Stat buff applied while the item is in the backpack.

    Parameters
    ----------
    stat : str
        Which stat is buffed (e.g. "armor", "speed", "luck").
    value : int
        Magnitude of the buff.
    """

    type_id = "buff"

    def __init__(self, stat: str = "armor", value: int = 1) -> None:
        self.stat = stat
        self.value = value

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.type_id,
            "stat": self.stat,
            "value": self.value,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "BuffComponent":
        return cls(
            stat=data.get("stat", "armor"),
            value=data.get("value", 1),
        )

    def summary(self) -> str:
        return f"Buff {self.stat} +{self.value}"
