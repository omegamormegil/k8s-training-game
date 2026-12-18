# Changelog

## 1.6 (beta)

Each exercise uses its own object names, so one exercise's leftovers can't
hand another its answer. Still in beta until the public release.

- Exercises no longer share object names in `game-lab`, so one Exercise's
  leftovers can't start another with its answer already in place (#66).
  These Exercises' objects are renamed:
  - `cka-01-rbac-t3`: `ci-runner`, `deploy-runner` and `build-runner`, with
    Roles `ci-pod-reader`, `deploy-config-viewer` and `build-service-editor`,
    and RoleBindings `ci-runner-pod-reader`, `deploy-runner-config-viewer`
    and `build-runner-service-editor`.
  - `cka-01-rbac-t4`: `monitor-bot`, Roles `pod-watcher` and
    `configmap-watcher`, RoleBinding `monitor-bot-pods`.
  - `cka-01-etcd-t2`: Pod `etcd-restore-lab`.
  - `cka-02-deploy-t2`: `catalog`, `cart`, `search`; `cka-02-deploy-t3`:
    `forum`, `wiki`, `news`.
  - `cka-03-svc-t2`: `inventory`, `payments`, `orders`; `cka-03-svc-t3`:
    `reviews`.
  - `cka-04-pv-t2`: `claim-pv` and `claim-pvc`; `cka-04-pv-t3`: `mount-pv`
    and `mount-pvc`. Each PV is now kept for its own claim.
  - `cka-04-cm-vol-t1`: `mounted-config` and `env-secret`.
  - `cka-05-comp-t2`: Pod `crash-loop`; `cka-05-net-t1`: Deployment
    `ledger`.
  - `ckad-02-canary-t1`: `storefront` and `storefront-canary`.
  - `ckad-03-startup-t1`: Pod `slow-starter`; `ckad-03-exec-t1`: Pod
    `exec-target`.
  - `ckad-05-app-to-app-t1`: `catalog-api`.

  If you're partway through one of these, press `r` to reset it. The
  Exercises that kept the old names now remove them when an Attempt
  starts, so objects left over from 1.5 don't count as your answer.
- A content test fails when two Exercises check for, read or create the
  same object, unless it's allowed with a reason (#66).

## 1.5 (beta)

Tells new players how a round works: the game in one terminal, kubectl in
another. Still in beta until the public release.

- New players are told how a round works: keep the game open, type your
  `kubectl` commands in another terminal, then come back and press `c`. The
  game shows this as "How to play" before the main menu until you open your
  first exercise; `?` on the main menu shows it again. Setup's closing message
  and the README say the same, with the `export KUBECONFIG=...` line for a
  terminal opened before setup, and the exercise screen reminds you (#65).
- The main menu's warning about kubectl in the game's own terminal now says
  what's wrong ("kubectl in this terminal isn't set up for the game's
  cluster") instead of a title that read as if all was well (#65).

## 1.4 (beta)

One command to start the game from anywhere, and Reattempts without the
extra questions. Still in beta until the public release.

- One command starts the game: `k8s-quest`, from any folder. Setup links
  `~/.local/bin/k8s-quest` to the game and adds `~/.local/bin` to your shell
  profile's `PATH` if it isn't on it; re-run `./setup.sh` (or `setup.ps1` on
  Windows) to get it. `./setup.sh --uninstall` removes the link and the line.
- The game finds its own virtual environment: `./k8s-quest.py` and
  `python3 k8s-quest.py` work without `source .venv/bin/activate`. Without a
  `.venv` it says to run `./setup.sh`.
- On macOS the game starts the `k0s` VM when it's stopped (after a reboot,
  say) and waits for the node to be Ready, so `limactl start k0s` is no
  longer needed first. If the VM doesn't start, the startup checks say how
  to start it by hand (#64).
- A Reattempt starts as soon as you press `a`: there's no y/n question, and
  the "Reattempt started" message stays on the exercise screen instead of
  waiting for Enter. The "Exercise complete!" prompt offers `a` too, to try
  the exercise again straight away on its next Variant (#63).
- Opening a passed exercise from Review no longer resets it: it opens showing
  the attempt as passed, with your resources left as they are; press `a` to
  Reattempt it (#63).

## 1.3 (beta)

Reattempts that can't be replayed from terminal history, hints that stay on
screen, links to the official docs, and the game's own kubeconfig. Still in
beta until the public release.

- The game is now started with `python k8s-quest.py` (it was `python main.py`).
  There is no `main.py` any more: if you already have a checkout, just use
  the new name (re-running setup is not needed, but is safe, and its closing
  message shows the new command).
- Three Exercises no longer pass before you do anything: `cka-05-comp-t2`
  starts a crash-looping Pod for you to find and delete, `cka-03-svc-t3` has a
  Service with the wrong targetPort to fix, and `cka-01-rbac-t4` has a
  RoleBinding that points at the wrong Role, which you delete and recreate. A
  content test now flags any new Exercise graded only by a command's output.
- Four look-up Exercises (`cka-03-dns-t1`, `cka-05-comp-t1`, `ckad-02-api-t1`,
  `ckad-03-exec-t1`) no longer pass on their own: the game asks a question
  only running the command can answer, and grades the reply. This needs a new
  `answer` check type; see "Available check types" in the README (#62).
- Reattempting an Exercise plays a different Variant of it (another name,
  image, replica count, label, schedule, ...), so a command recalled from
  your shell history no longer passes as it is. 16 Exercises have Variants so
  far; see "Variants" in the README to give an Exercise some.
- Hints stay on the Exercise screen: `h` no longer stops on "press enter", and
  every hint revealed in the Attempt is shown under the prompt (and docs
  links) until you move to another Exercise or reset or Reattempt. The key
  legend shows the next hint (`h next hint (2/4)`). A failed check's results
  stay on screen with them rather than waiting for Enter, and so does the
  warning for an unrecognized key.
- `h` shows the first hint of an attempt straight away; it no longer asks you
  to confirm first.
- Every Exercise links the section of the official docs it practises (the
  `docs:` field). The Exercise screen shows the link, clickable where the
  terminal supports it, with the URL alongside. The content tests check each
  link, and `K8S_QUEST_CHECK_LINKS=1` checks that the anchors still exist.
- A NotReady node no longer passes the startup "node Ready" check. A node
  that is Ready but cordoned (`Ready,SchedulingDisabled`) still does.
- The game always plays against its own kubeconfig, now
  `~/.kube/k8s-quest.config` (it still finds `~/.kube/k0s.config` from older
  installs), or the one given with `--kubeconfig`. An exported `KUBECONFIG`
  no longer points the game at another cluster.
- At startup the game warns when `kubectl` in your terminal points at a
  different cluster from the game's, or at none, and gives the
  `export KUBECONFIG=...` line to fix it.
- Setup writes `~/.kube/k8s-quest.config`, and re-running it replaces the
  `KUBECONFIG` line an older setup added to your shell profile.

## 1.2 (beta)

One-step setup on macOS, Linux and Windows. Still in beta until the public
release; the Windows installer is being tested on real machines as part of
the beta.

- `./setup.sh` sets up a Mac in one command: it installs the missing
  prerequisites (asking first), starts or reuses the `k0s` Lima VM, points
  `KUBECONFIG` at it in your shell profile once, creates the virtual
  environment and checks the game and the cluster. Safe to re-run;
  `./setup.sh --uninstall` reverses it.
- `./setup.sh` also sets up Linux (Debian/Ubuntu with apt, Fedora/RHEL with
  dnf): it installs git, curl and Python, downloads kubectl for x86-64 or
  ARM64 and checks its checksum, installs or reuses k0s on the machine
  (asking before each use of sudo), then finishes like on macOS.
- `setup.ps1` sets up Windows: it installs WSL2 and the Ubuntu distro if
  they're missing (saying when Windows needs a restart), turns on systemd in
  Ubuntu, copies the game into `~/k8s-quest` there and runs `./setup.sh`
  inside it. Safe to re-run; `setup.ps1 -Uninstall` reverses it and offers to
  delete the distro only if setup installed it.
- `scripts/install_k0s.sh` is safe to re-run on Linux: it reuses an
  existing k0s install and starts it if it's stopped.

## 1.1 (beta)

The first release for playtesting. It stays in beta until the public release.

**Story Rewards**
- Every Exercise passed for the first time plays the next Chapter of a
  57-Chapter pixel-art Story (one Chapter per Exercise), replacing the ASCII
  Rewards. Each Scene has three Endings, chosen by how the Exercise was
  passed: Big success (Mastered, no hints), Moderate success and Poor outcome.
  Reattempts replay the same Chapter with the new Ending.
- The Story is set in two worlds, a quest world and a starship world, with
  five accidental crossovers. Big success Endings run 1 to 2 seconds longer.
- Scenes may carry a one-line caption.
- A Launch teaser plays at startup, and celebrations play when a Competency
  or a Track is mastered.
- `scripts/preview_rewards.py` previews and reviews Scenes and the Cast
  library (Endings shown worst first).

**Progress and play**
- Completion levels per Attempt: Not completed, Assisted (with the highest
  Hint level used) or Mastered.
- Reattempt a completed Exercise for a better Completion level.
- Track reset from the Track menu (type `yes` in full; refuses when the
  cluster is unreachable).
- Leave feedback on an Exercise: a one-line note with an optional 1–5
  rating, saved to a local file to share by hand.
- Setup warnings are shown in the game, and long setups show that they are
  running.
- Multi-line hints keep their line breaks.

**Exercises and grading**
- Tracks load from content folders (`content/cka`, `content/ckad`).
- Every Exercise is self-contained: setup runs only from its starting state,
  and cleanup is complete.
- Stricter grading: etcd backup and restore are checked against a real
  practice etcd; node Exercises are graded from real node state; the
  top-memory Exercise checks which Pod really uses the most memory;
  `container_image` matches the full image reference.
- Removed `cka-02-static-t1` (no static Pods to grade on k0s) and the manual
  check type. The game now has 57 Exercises (34 CKA, 23 CKAD).
- Game shell commands run against the resolved kubeconfig, including the
  `k0s.config` fallback.

**Project**
- Renamed to k8s-quest, with a domain glossary (`GLOSSARY.md`) and ADRs.
- Tests that run without a cluster.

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
