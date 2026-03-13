# Backpack Editor

A **Backpack Battles–style** grid editor built with **Pygame + pygame\_gui**.
Design, edit, and test item placement, rotation, and adjacency-trigger logic
on an 8 × 8 backpack grid — all driven by YAML data files.

![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)

---

## Features

### Grid Editor
- **8 × 8 backpack grid** with coordinate labels and cell highlighting.
- **Pick & place** — click an item in the left panel, preview it on the
  grid (green = valid, red = collision), and left-click to place.
- **Rotation** — press **R** to rotate the held item 90° clockwise.
- **Remove** — right-click any occupied cell to remove its item.
- **Selection** — left-click a placed item to select it (yellow highlight)
  and inspect / edit its properties.

### Data-Driven Items (YAML)
- Every item is defined in a standalone `data/items/*.yaml` file.
- No hard-coded item logic — shapes, colours, tags, and components all
  come from YAML.
- Schema reference lives in `data/_schema.yaml`.

### Property Inspector
- Edit **name**, **color** (RGB), **tags**, and **shape** (cell offsets)
  of the selected item in real time.
- **Add / delete components** (Damage, Heal, Trigger, Buff).
- Click **Save Item YAML** to write changes back to disk.

### Item Management
- **New (Blank)** — create a single-cell item with a unique name and
  save its YAML automatically.
- **New (Copy)** — deep-copy the selected item (including components and
  tags) with a unique name.
- **Delete** — remove the item from the grid and move its YAML to
  `data/items/_trash/` (recycle, not permanent delete).
- **Reload YAML** — hot-reload all item definitions at runtime.

### Grid Save / Load
- **Ctrl+S** / **Ctrl+O** — save or load the entire grid layout to/from
  `backpack_save.json` (JSON format, version-stamped).
- **Clear All** — wipe the grid in one click.

### Component & Behavior System
- Four built-in component types: `damage`, `heal`, `trigger`, `buff`.
- **Component Registry** — register new component classes with a
  decorator; the YAML loader picks them up automatically.
- **Behavior Registry** — attach runtime logic to components by name
  (e.g. `double_damage`, `amplify_buff`).  YAML files reference
  behaviors via a `behavior:` key.
- **Tag-based trigger matching** — `TriggerComponent` can require that
  the adjacent item carries specific tags before firing.

### Validation
- Pre-save validation checks name length, duplicate names, anchor cell,
  color range, and component integrity.
- Parse helpers for color strings (`"255, 128, 0"`), tag strings
  (`"weapon, metal"`), and shape strings (`"0,0  1,0  2,0  2,1"`).

---

## Architecture

```
backpack_editor/
├── main.py                  # Entry point
├── editor.py                # Shim → ui/editor.py
├── constants.py             # Window, grid, panel layout constants
├── item.py                  # Item model (offsets, rotation, serialisation)
├── component.py             # Component ABC + registry + built-in types
│                            #   DamageComponent, HealComponent,
│                            #   TriggerComponent, BuffComponent
│                            # Behavior registry + built-in behaviors
├── grid_model.py            # Pure-logic grid (no pygame dependency)
├── grid.py                  # Backward-compat shim → GridRenderer
├── item_loader.py           # YAML loader, ItemTemplate, save/delete helpers
├── item_catalog.py          # High-level CRUD for item templates
├── validation.py            # Pre-save validation + parse helpers
├── save_load.py             # JSON grid save / load
└── ui/
    ├── editor.py            # Thin coordinator: main loop + event routing
    ├── grid_renderer.py     # Pygame drawing for the grid
    ├── item_list_panel.py   # Left panel: item template buttons
    ├── property_panel.py    # Bottom panel: property inspector
    └── toolbar_panel.py     # Right panel: file ops + item management
```

### Design Principles

| Layer | Responsibility |
|-------|----------------|
| **Pure logic** (`grid_model`, `item`, `component`, `validation`) | Zero pygame dependency. Fully unit-testable. |
| **Data layer** (`item_loader`, `item_catalog`) | YAML I/O, template registry, CRUD operations. |
| **UI panels** (`item_list_panel`, `property_panel`, `toolbar_panel`) | Self-contained widgets. Communicate via callbacks — no cross-panel imports. |
| **Coordinator** (`ui/editor.py`) | Owns the main loop, wires callbacks between panels, handles grid ↔ catalog coordination. |

---

## Quick Start

### Prerequisites

- Python 3.12+
- A virtual environment (recommended)

### Install

```bash
# Create and activate a virtualenv
python -m venv venv
source venv/bin/activate

# Install the package (editable mode for development)
pip install -e .
```

### Run the Editor

```bash
# Either:
backpack-editor

# Or:
python -m backpack_editor.main
```

### Run Tests

```bash
pip install pytest
python -m pytest test/ -v
```

408 tests covering grid logic, item model, rotation, components,
tags, triggers, YAML loading/saving, validation, catalog CRUD,
and all UI panels.

---

## YAML Item Schema

Each file in `data/items/` defines one item.  See `data/_schema.yaml`
for the full reference.

### Minimal Example

```yaml
id: iron_sword
shape:
  - [0, 0]
  - [1, 0]
  - [2, 0]
color: [200, 50, 50]
```

### Full Example

```yaml
id: iron_sword
name: Iron Sword
description: "A sturdy blade forged from iron."
shape:
  - [0, 0]
  - [1, 0]
  - [2, 0]
  - [2, 1]
color: [230, 160, 50]
tags: [weapon, metal]
components:
  - type: damage
    amount: 3
  - type: trigger
    event: on_adjacent
    effect: double_damage
    behavior: double_damage
    required_tags: [weapon]
```

### Fields

| Field | Required | Description |
|-------|----------|-------------|
| `id` | ✅ | Unique slug (`[a-z][a-z0-9_]*`). |
| `shape` | ✅ | List of `[row, col]` offsets. Must include `[0, 0]`. |
| `color` | ✅ | `[R, G, B]` (0–255). |
| `name` | — | Display name (defaults to `id`). |
| `description` | — | Flavour text. |
| `tags` | — | String labels for trigger matching. |
| `components` | — | List of component dicts (see below). |
| `evolution` | — | Reserved for future item-evolution feature. |

### Component Types

| `type` | Parameters | Description |
|--------|------------|-------------|
| `damage` | `amount` | Flat damage value. |
| `heal` | `amount` | Healing value. |
| `trigger` | `event`, `effect`, `required_tags`, `behavior` | Fires when a condition is met (e.g. adjacent item has matching tags). |
| `buff` | `stat`, `value` | Stat buff while the item is in the backpack. |

The `behavior` field (optional) names a function in the Behavior
Registry that gets bound to the component at load time.

### Built-in Behaviors

| Name | Effect |
|------|--------|
| `double_damage` | Doubles the damage of neighboring weapon items. |
| `heal_on_adjacent` | Placeholder for adjacency-based healing. |
| `amplify_buff` | Increases buff values of neighbors by 50%. |

---

## Keyboard Shortcuts

| Key | Action |
|-----|--------|
| **R** | Rotate held item 90° CW |
| **Escape** | Drop held item / deselect |
| **Ctrl+S** | Save grid to JSON |
| **Ctrl+O** | Load grid from JSON |

---

## Project Structure (Tests)

```
test/
├── test_item.py              # Item model, rotation, serialisation
├── test_component.py         # Component registry, built-in types
├── test_behavior.py          # Behavior registry, bind_behavior
├── test_tag.py               # Tag system, trigger matching
├── test_grid.py              # GridModel placement, removal, bounds
├── test_editor.py            # Placement / preview collision logic
├── test_save_load.py         # JSON grid save / load round-trip
├── test_item_loader.py       # YAML loading, validation, templates
├── test_yaml_write.py        # YAML write-back, round-trip
├── test_data_editor.py       # Validation, parse helpers, property editing
├── test_item_catalog.py      # Catalog CRUD (create, copy, delete, save)
├── test_item_list_panel.py   # Left panel widget + callback tests
├── test_property_panel.py    # Rename / selection logic
├── test_property_panel_ui.py # Property panel widget tests
└── test_toolbar_panel.py     # Toolbar button dispatch tests
```

---

## License

This project is currently unlicensed (private / educational use).
