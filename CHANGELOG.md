# Changelog

## 0.3

- After a check passes, the game now offers a direct "next task" prompt
  (`n` to advance, Enter/`b` to return to the list) instead of silently
  returning to the same task screen — chains through an entire objective
  without manual back-and-forth navigation.

## 0.2

- Standardized every task's hints to a consistent 4-level progression:
  1. Conceptual explanation (what the mechanism is and why)
  2. Pointer to `kubectl <cmd> --help` or `kubectl explain <field>` for
     self-directed discovery
  3. Partial command/manifest with key values blanked out (`___`)
  4. The exact, complete command or manifest
- Applies uniformly across all 58 tasks in both CKA and CKAD content.

## 0.1

Initial release.

- Terminal game engine (`main.py` + `game/`) with menu navigation, hints,
  per-task reset, and JSON-persisted progress.
- 58 hand-authored tasks across all 5 CKA domains and all 5 CKAD domains,
  defined declaratively in `content/*.yaml`.
- Validator engine that checks live cluster state via `kubectl` (resource
  existence, JSONPath field checks, replica counts, RBAC via
  `kubectl auth can-i`, and more), extensible by adding a method to
  `game/validator.py`.
- `scripts/install_k0s.sh` for Linux, with automatic delegation to
  `scripts/install_k0s_macos.sh` (Lima-based) on macOS.
- `game/diagnostics.py`: preflight environment checks (kubectl installed,
  KUBECONFIG resolved, kubeconfig file exists, cluster reachable, node
  Ready) with targeted fix suggestions, including Lima-VM-specific guidance
  on macOS.
