---
title: Bases compatibility
kind: reference
scope: voice-harness
status: current
reviewed: 2026-12-15
---

# Obsidian Bases compatibility

An approved folder acts as the vault. Monitor and the headless reader use
the same index and query engine. See [Bases](operations.md#bases) for setup,
editing controls and CLI examples.

| Feature | Voice Harness behavior | Limits |
|---|---|---|
| Files and embeds | Create and edit YAML `.base` files. Open saved views by name or embed them in Markdown and Canvas previews. Inline `base` blocks use the host file for `this`. | Canvas preview displays content only. Use a Canvas editor to arrange nodes. |
| Queries | Apply global and view filters, formulas, link lookups, search, manual groups and custom summaries. | Supported attachments appear alongside notes. Filter with `file.ext == "md"` for notes only. Expression work and result sizes are bounded. |
| Tables | Edit typed properties, paste cells, undo edits and save column settings. | A conflict can stop a bulk edit after some cells have been saved. Check the completed edits before continuing. |
| Lists and cards | Choose list markers and separators or configure card size and covers. | Remote cover images contact their hosts when displayed. |
| Kanban | Create notes in columns, reorder groups and drag cards to change a property or folder. | Moves require an editable grouping key. New notes inherit simple filter conditions and may fall outside a complex view. |
| Map | Plot coordinates with optional icons and colors. Use HTTPS backgrounds or leave the tile list empty for pins only. | Tile availability depends on the provider. |

## Verification

Synthetic fixtures in `test_bases.py` and `test_workspace.py` exercise queries,
edits, embeds, card moves and map rendering. For installed acceptance, open
a disposable copy in both applications and check that saved settings and
edits round-trip. Verify the chosen tile provider separately. Plugin-defined
views and functions are outside this compatibility check.

[Shared view contract](adr/074-bases-view-compatibility.md) ·
[Obsidian Bases reference](https://obsidian.md/help/bases/syntax)
