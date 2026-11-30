# Changelog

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
