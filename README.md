# k8s-quest

**Version:** 1.5 (beta)

A terminal-based learning game that teaches Kubernetes command-line skills by
walking you through the CKA and CKAD exam curricula, exercise by exercise — against a
**real k0s cluster**, not a simulation. Every exercise is graded by inspecting
actual live cluster state through `kubectl`.

## How it works

- The game presents you an exercise ("Create a Deployment named `web`...").
- You do the work yourself, in your own terminal, against your k0s cluster.
- You come back to the game and press `c` to check — it runs a set of
  declarative checks (resource exists? right image? right label? RBAC
  actually grants access?) against the cluster and tells you what passed
  or failed.
- Progress is saved locally so you can stop and resume any time.
- Each exercise records a Completion level: **Mastered** if you passed
  without revealing any hints, **Assisted** (with the highest hint level
  you revealed) otherwise. You keep the best level you've reached.
- Each pass plays a Reward: a short pixel-art Scene in a fantasy-quest or
  starship vein. Together the Scenes tell one Story, a Chapter at a time:
  your first completion of any Exercise plays the next Chapter, and that
  Exercise keeps its Chapter, so a Reattempt replays it. Every Scene has
  three Endings, and the fewer hints you revealed, the better the one you
  get: the Big success if you used none, the Moderate success after one or
  two, the Poor outcome (small and comic) after three or four. Any key
  skips it.
- The game opens with a Launch teaser: a two-second pixel-art Scene picked
  at random. Any key skips it.
- Milestone celebrations mark the big moments. Mastering the last Exercise
  of a Competency plays a Competency celebration after that Exercise's
  Reward, and mastering the last Exercise of a whole Track plays the Track
  finale, the biggest piece in the game, instead. Mastering a Domain gets a
  one-line message. Any key skips a celebration.

Content is organized the same way the real exams are:

```
CKA  (25% Cluster Architecture / 15% Workloads & Scheduling /
      20% Services & Networking / 10% Storage / 30% Troubleshooting)
CKAD (20% App Design & Build / 20% App Deployment /
      15% Observability & Maintenance / 25% Environment, Config & Security /
      20% Services & Networking)
```

Each Track (CKA, CKAD) is made of Domains, each Domain of Competencies, and
each Competency of a handful of concrete, checkable Exercises. See
`GLOSSARY.md` for the exact meaning of each term. Every folder under
`content/` is a Track, and the main menu lists whichever Tracks it finds (see
[Adding a Track](#adding-a-track)).

## Installation

k8s-quest runs in your terminal and plays against a real single-node k0s
cluster on your own machine. Use a cluster made for practice: the Exercises
create and delete resources, label and cordon the node, and take etcd
snapshots, so don't point the game at a cluster you care about.

### Quick setup

On a Mac, or on Linux from the Debian/Ubuntu or Fedora/RHEL families, one
command installs whatever is missing and gets the game ready:

```bash
git clone https://github.com/omegamormegil/k8s-training-game.git k8s-quest
cd k8s-quest
./setup.sh
```

It asks before installing anything, then:

- **macOS:** installs Homebrew, git, Python 3, Lima and kubectl if they're
  missing, and creates the `k0s` Lima VM with a single-node k0s cluster, or
  reuses one that already exists (the first run downloads a Linux image and
  takes a few minutes);
- **Linux:** installs git, curl and Python 3 with `apt` or `dnf` if they're
  missing, downloads kubectl for your machine (x86-64 or ARM64) from
  dl.k8s.io, and installs k0s as a single-node cluster on the machine, or
  reuses the k0s that's already there. Anything that needs `sudo` asks
  first;
- writes the kubeconfig to `~/.kube/k8s-quest.config` and adds
  `export KUBECONFIG=$HOME/.kube/k8s-quest.config` to your shell profile once
  (`~/.zshrc` for zsh; for bash, `~/.bash_profile` on macOS and `~/.bashrc`
  on Linux);
- creates `.venv` and installs the Python dependencies;
- links `~/.local/bin/k8s-quest` to the game's `k8s-quest.py`, so you can
  start it from any folder, and adds `~/.local/bin` to your shell profile's
  `PATH` if it isn't on it already;
- finishes by running `./k8s-quest.py --version` and `kubectl get nodes`.

It is safe to re-run: it skips what is already done, and if a step fails it
says which one and what to do next. `./setup.sh --yes` answers yes to every
question. Then open a new terminal and [start the game](#5-start-the-game).

#### Windows

k0s doesn't run on Windows itself, so the game runs in Ubuntu under
[WSL2](https://learn.microsoft.com/windows/wsl/), the Windows Subsystem for
Linux. Download the game (`git clone` as above, or **Code > Download ZIP** on
GitHub and unzip it), then in PowerShell, in the game's folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

It asks before installing anything, then:

- installs WSL2 if it's missing. Windows asks for administrator permission,
  and you usually need to **restart Windows** afterwards; run `setup.ps1`
  again after the restart and it carries on;
- installs the `Ubuntu` distro if it's missing. Ubuntu asks you to pick a
  Linux user name and password (they don't need to match your Windows
  ones); if you then see a Linux prompt, type `exit` to let setup carry on;
- turns on systemd in Ubuntu's `/etc/wsl.conf` if it's off (k0s runs as a
  systemd service) and restarts Ubuntu;
- copies the game into `~/k8s-quest` inside Ubuntu (it's faster there than on
  `C:`) as a git clone of the version you downloaded, so `git pull` there
  updates it, then runs `./setup.sh` there, which sets up Linux as above and asks
  for your Linux password when it uses `sudo`.

Then open **Ubuntu** in [Windows Terminal](https://aka.ms/terminal), which
shows the game's colours and pixel art best (the old console window may not),
and start the game:

```bash
k8s-quest
```

k0s starts by itself each time Ubuntu starts. `setup.ps1` is safe to re-run
the same way, and `setup.ps1 -Yes` answers yes to every question.

To do it by hand, follow the steps below.

### What you need

- **macOS** (Apple silicon or Intel), **Linux** from the Ubuntu/Debian
  family (where the k0s script is tested), or **Windows 10** (version 2004 or
  newer) or **Windows 11** with WSL2, where you follow the Linux steps inside
  Ubuntu (the [Windows quick setup](#windows) does that for you).
- **Python 3.9 or newer**, **git** and, on Linux, **curl**, **sudo** and
  **kubectl**. On macOS the setup script installs Lima and kubectl for you
  with Homebrew.
- A terminal with true colour shows the pixel art best.

### 1. Install the prerequisites

**macOS:**

```bash
# Homebrew, if `brew --version` doesn't print a version (https://brew.sh)
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# git and Python 3
brew install git python

# Check: Python must be 3.9 or newer
python3 --version
git --version
```

**Linux (Ubuntu/Debian):**

```bash
# git, curl and Python 3 with venv
sudo apt update
sudo apt install -y git curl python3 python3-venv python3-pip

# kubectl (x86-64; on ARM replace amd64 with arm64 in the URL)
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl
rm kubectl

# Check: Python must be 3.9 or newer
python3 --version
kubectl version --client
```

### 2. Get the game

```bash
git clone https://github.com/omegamormegil/k8s-training-game.git k8s-quest
cd k8s-quest
```

### 3. Set up a k0s cluster

Skip this if you already run a practice k0s cluster: copy its kubeconfig to
`~/.kube/k8s-quest.config`, or pass `--kubeconfig` when you start the game.

```bash
./scripts/install_k0s.sh
```

- **macOS:** k0s has no native macOS build, so the script installs
  [Lima](https://lima-vm.io) and kubectl with Homebrew and runs k0s inside a
  small Linux VM named `k0s`. The first run downloads a Linux image and takes
  a few minutes.
- **Linux:** the script installs k0s on the host as a single node
  (controller and worker combined) and asks for your `sudo` password.

Either way it writes the cluster's kubeconfig to `~/.kube/k8s-quest.config`. Point
`kubectl` at it now and in every new terminal:

```bash
# macOS (zsh)
echo 'export KUBECONFIG=$HOME/.kube/k8s-quest.config' >> ~/.zshrc
source ~/.zshrc

# Linux (bash)
echo 'export KUBECONFIG=$HOME/.kube/k8s-quest.config' >> ~/.bashrc
source ~/.bashrc
```

Check the cluster: you should see one node with STATUS `Ready`.

```bash
kubectl get nodes
```

### 4. Install the game's Python dependencies

From the `k8s-quest` folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 5. Start the game

From the `k8s-quest` folder (there's no need to activate the venv: the game
finds `.venv` itself):

```bash
./k8s-quest.py --version         # prints: k8s-quest 1.5-beta
./k8s-quest.py
```

To start it from any folder as `k8s-quest`, link it into a folder on your
`PATH`, as setup does (if `~/.local/bin` isn't on your `PATH`, add
`export PATH="$HOME/.local/bin:$PATH"` to your shell profile):

```bash
mkdir -p ~/.local/bin
ln -s "$PWD/k8s-quest.py" ~/.local/bin/k8s-quest
```

The game always plays against its own kubeconfig, `~/.kube/k8s-quest.config`
(or the one you pass with `--kubeconfig`), never whatever `KUBECONFIG` points
at, so pointing kubectl at another cluster can't point the game at it too.
On startup it checks that `kubectl` is installed, that its kubeconfig exists,
that the cluster answers and that the node is Ready. On macOS, if the `k0s`
VM is stopped (after a reboot, say), it starts it and waits for the node to
be Ready first. If anything is wrong it says what and how to fix it. It
also checks that `kubectl` in the terminal you started it from reaches the
same cluster, and warns you if it doesn't, since the commands you type there
would go somewhere else.

### Each time you play

```bash
k8s-quest                        # or ./k8s-quest.py from the k8s-quest folder
```

On macOS the game starts the `k0s` VM if it isn't running (after a reboot,
say); on Linux and WSL, k0s starts by itself at boot.

When you're done on macOS, `limactl stop k0s` frees the VM's memory.

### Updating

```bash
cd k8s-quest
git pull
.venv/bin/pip install -r requirements.txt
```

Your progress is kept in `~/.k8s_learning_game/` and survives updates.

### Uninstalling

If you used `./setup.sh`:

```bash
./setup.sh --uninstall
```

It asks first, then deletes the cluster (the `k0s` VM on macOS; on Linux it
runs `k0s reset`, after which you should reboot), asking again if the cluster
was there before setup. It also deletes `~/.kube/k8s-quest.config`, the
`KUBECONFIG` and `PATH` lines setup added to your shell profile, `.venv` and
the `~/.local/bin/k8s-quest` link (if it points at this checkout). The tools
it installed (Homebrew's on macOS; the packages, kubectl and k0s on Linux) stay.

On Windows, from PowerShell in the folder you ran setup from:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1 -Uninstall
```

It runs `./setup.sh --uninstall` inside Ubuntu (then restart Ubuntu with
`wsl --terminate Ubuntu` rather than rebooting). If setup installed the
Ubuntu distro, it then offers to delete it, which deletes everything in
it, so it asks even with `-Yes`. `~/k8s-quest` and WSL itself stay.

To remove everything else, or if you set up by hand:

```bash
# The cluster, macOS
limactl stop k0s
limactl delete k0s

# The cluster, Linux (then reboot, as k0s recommends)
sudo k0s stop
sudo k0s reset

# Your progress and feedback
rm -rf ~/.k8s_learning_game

# The game
rm -rf k8s-quest
```

## Playing

```bash
k8s-quest
```

You play in two terminals. The game runs in one: it shows each exercise and
checks your work. You type your `kubectl` commands in another, then come back
to the game and press `c` to check. A terminal opened after setup already
reaches the game's practice cluster; in one opened before, run
`export KUBECONFIG=$HOME/.kube/k8s-quest.config` first. The game shows this
as "How to play" before the main menu until you open your first exercise, and
`?` on the main menu shows it again. If kubectl in the terminal you start the
game from doesn't reach the game's cluster, the main menu warns you.

The game will create a `game-lab` namespace on startup and use it as the
default workspace for exercises (each exercise's prompt says which namespace to
use — a few cluster-scoped exercises, like RBAC ClusterRoles or node taints,
intentionally step outside it).

Useful flags:

```bash
k8s-quest --kubeconfig /path/to/config   # play against another practice cluster
k8s-quest --reset-progress               # wipe saved progress (and the Story) and exit
k8s-quest --no-animations                # no Launch teaser, Reward Scenes or Milestone celebrations
k8s-quest status                         # print every exercise's Completion level and Hint level, then exit
k8s-quest status --track cka --not-mastered   # just the CKA exercises not yet Mastered
```

In-game, at an exercise screen:

| Key | Action |
|-----|--------|
| `c` | Run the checks for this exercise against your live cluster |
| `h` | Reveal the next hint straight away (the legend shows which, e.g. `h next hint (2/4)`, and `h hints: all 4 shown` after the last); an attempt that reveals any hint can't be Mastered. Revealed hints stay on the exercise screen |
| `r` | Reset this exercise (runs its cleanup commands, then its setup commands, and starts a new attempt with no hints revealed; your Completion level is kept) |
| `a` | Reattempt a completed exercise (only once the current attempt has passed): it starts straight away, resetting the exercise the same way as `r` and moving on to its next Variant, so you start from scratch with no hints revealed, to try for a better Completion level; your best level is kept |
| `f` | Leave feedback on this exercise (see [Feedback](#feedback)) |
| `b` | Back to the exercise list |
| `q` | Quit |

Once a check passes, the game prompts you directly: press `n` to jump
straight into the next exercise in that competency, `a` to Reattempt this one
straight away, or Enter/`b` to return to the exercise list instead. No need
to manually back out and re-select — it chains through every exercise in a
competency if you keep pressing `c` then `n`. That prompt also offers `f` to
leave feedback; afterwards the same prompt comes back.

An attempt starts the first time you open an exercise and again whenever
you reset it with `r` or Reattempt it with `a`. Only then do the exercise's setup commands run, so
leaving and re-opening an exercise — mid-attempt or after passing — keeps
whatever you changed in the cluster. Hints you reveal stay on the exercise
screen, in order, below the prompt, for the rest of the attempt: pressing `h`
goes straight back to the prompt, and they are still there after a failed
check, or if you leave and come back. A failed check's results stay on screen
under them until your next key. Moving to another exercise, or a reset or
Reattempt (which start a new attempt), clears them. Once an attempt has passed, checking
again won't change its level. The exercise screen then shows your best level
and offers `a` to Reattempt: to master an exercise you passed with hints,
Reattempt it and pass without revealing any. A Reattempt never lowers your
level — a Reattempt that uses hints leaves Mastered as Mastered.

To see which exercises aren't Mastered yet, choose Review on the main menu
(after "Cluster status" and "Reset all progress"). It
lists every exercise, Track by Track and Competency by Competency, with its
Completion level and the highest Hint level revealed in the pass that earned
it. Press `f` to show only the exercises not yet Mastered (and again to show
all), or type an exercise's number to go back to it. It opens as you left
it: an attempt that has passed shows as passed, with your resources left as
they are, and `a` there starts a Reattempt. Once it passes, Enter takes you
back to Review. `k8s-quest status` prints the same
table without starting the game; `--track` limits it to one Track and
`--not-mastered` to the exercises not yet Mastered.

If you get stuck between attempts and want a clean slate for one exercise's
resources without losing overall progress, `r` (reset) is your friend.

To start a whole Track over, press `r` at the Track's domain list. After you
confirm by typing `yes`, this Track reset runs every exercise's cleanup commands (removing
their resources from the cluster) and clears that Track's progress, so every
exercise in it is Not completed with no attempt under way; each one's setup
runs again when you next open it. Other Tracks keep their progress, and the
Story isn't rewound: passing an exercise again replays the Chapter it already
earned. To clear progress in every Track, including the Story, use "Reset all
progress" on the main menu (or `--reset-progress`).

### Feedback

If an exercise wasn't very good (an unclear prompt, a wrong hint, a flaky
check, too easy or too hard), press `f` on its screen or at the prompt after
it passes. Rate it with a single key from 1 to 5 (or Enter or Esc to skip the rating),
then type a one-line comment; an empty comment cancels and saves nothing.
Feedback never interrupts play: ignore `f` and nothing changes.

Each piece of feedback is appended to `~/.k8s_learning_game/feedback.md`, next
to `progress.json`, as a Markdown entry like this:

```markdown
## Feedback on cka-01-etcd-t2

- **When:** 2026-12-08 14:03 UTC
- **Track:** CKA
- **Competency:** Perform etcd backup and restore
- **Exercise:** cka-01-etcd-t2
- **Attempt:** passed, Assisted
- **Hint level:** 2 (Discovery nudge)
- **Version:** 1.1-beta
- **Rating:** 2/5

> The check failed even though my restore worked.
```

Nothing is sent anywhere. To share it, paste the entries into a new issue at
<https://github.com/omegamormegil/k8s-training-game/issues> (or send the file
to the maintainer). The game
never reads the file back, and neither Track reset nor "Reset all progress" /
`--reset-progress` touches it; delete it yourself once it's shared.

To nuke the whole lab namespace and start fresh:

```bash
./scripts/reset_environment.sh
```

## Architecture

```
k8s-quest.py             # the launcher (setup links it as k8s-quest); re-runs itself with .venv's Python
game/
  cli.py                  # game loop / menu navigation
  models.py               # Track / Domain / Competency / Exercise dataclasses
  content_loader.py        # loads each content/<track>/ folder into a Track
  cluster.py               # thin kubectl wrapper (get/list/jsonpath/run)
  validator.py              # dispatches declarative checks -> pass/fail
  progress.py                # JSON-backed Completion levels and attempts
  feedback.py                # appends the learner's Feedback on an exercise to feedback.md
  review.py                  # which exercises the Review screen and `status` list
  rewards.py                 # loads Scenes; picks the Story's Chapter for a pass, or a Pool Scene (teasers, celebrations)
  milestones.py              # which Competency, Domain and Track a pass has just mastered
  ui.py                        # all rich-based terminal rendering
content/
  cka/track.yaml            # the CKA Track's metadata
  cka/*.yaml                # one file per CKA domain
  ckad/track.yaml           # the CKAD Track's metadata
  ckad/*.yaml                # one file per CKAD domain
rewards/
  README.md                  # the pixel-art guideline and Scene file format
  NNN_<scene>.yaml           # one pixel-art Scene per file, numbered by Chapter, with its three Endings
  teasers/<scene>.yaml       # the Launch teasers' Pool: one plays at random when the game starts
  celebrations/<scene>.yaml  # the Competency celebrations' Pool: one plays when a Competency is mastered
  finales/<scene>.yaml       # the Track finales' Pool: one plays when a Track is mastered
scripts/
  install_k0s.sh             # single-node k0s installer
  reset_environment.sh        # wipes the game-lab namespace
```

Progress is stored at `~/.k8s_learning_game/progress.json`, along with how
far the Story has reached and each Exercise's Chapter. Progress files from
earlier versions (which only recorded "complete") load with those exercises
as Assisted.

## Extending the content

Everything the game asks you to do lives in the YAML files under `content/`.
No Python changes are needed to add more exercises — just add a new entry
under `exercises:` in the relevant competency:

```yaml
- id: cka-01-rbac-t5           # must be unique across every Track
  prompt: |
    Create a ClusterRole named `node-viewer` that can get and list nodes.
  hints:                       # exactly four, from least to most help
    - "A ClusterRole grants permissions across the whole cluster, not one namespace."
    - "Run `kubectl create clusterrole --help`."
    - "kubectl create clusterrole <name> --verb=___ --resource=___"
    - "kubectl create clusterrole node-viewer --verb=get,list --resource=nodes"
  cleanup:                     # required: commands, or 'cleanup: none' (see below)
    - "kubectl delete clusterrole node-viewer --ignore-not-found"
  checks:
    - type: resource_exists
      kind: clusterrole
      name: node-viewer
  exam_tip: "ClusterRoles aren't namespaced — omit 'namespace' in checks for them."
```

### Multi-line hints and commands

Write a hint, setup or cleanup command that spans several lines (a manifest,
a heredoc, or a sequence of commands) as a literal block, `- |`, so it is
shown and run exactly as written, indentation included:

```yaml
  hints:
    - |
      apiVersion: v1
      kind: Pod
      metadata:
        name: web
```

Don't use a folded block, `- >`: folding joins the lines with spaces, so a
manifest or command sequence ends up mangled on one line. The content test
reports any hint written with `- >`; write a long one-sentence hint as a
single quoted line instead. Setup and cleanup commands may fold one long
command for readability, so for those the test reports only what looks like
a folded manifest, heredoc or command sequence.

### Variants

A Reattempt starts an Exercise over, but the command that passed last time is
still in the learner's shell history, so `Ctrl-R` and Enter would pass it
again without any recall. An Exercise can list `variants`: complete sets of
values. The first Attempt plays the first Variant and each Reattempt plays
the next, wrapping round, so the old command no longer passes as it is and
the learner has to reread the prompt.

```yaml
- id: cka-02-deploy-t1
  prompt: |
    Create a Deployment named `{{name}}` in `game-lab` running image
    `{{image}}` with {{replicas}} replicas.
  variants:                    # at least two; the first is the Exercise as first played
    - {name: web, image: "nginx:1.25", replicas: 3}
    - {name: shop, image: "nginx:1.27", replicas: 4}
    - {name: blog, image: "nginx:1.26", replicas: 2}
  hints:
    - "..."
    - "..."
    - "kubectl create deployment <name> --image=<image> --replicas=<n> -n <namespace>"
    - "kubectl create deployment {{name}} --image={{image}} --replicas={{replicas}} -n game-lab"
  cleanup:
    - "kubectl delete deployment {{name}} -n game-lab --ignore-not-found"
  checks:
    - type: replica_count
      kind: deployment
      name: "{{name}}"
      namespace: game-lab
      expected: "{{replicas}}"   # exactly one placeholder keeps its type: a number here
```

- Write the values as `{{name}}` placeholders in the prompt, all four hints,
  `setup`, `cleanup`, every check field and the `exam_tip`. Keep the `<blank>`
  style in a Partial-answer hint for the parts the learner fills in, and use
  placeholders for anything the hint states outright. The Full answer is the
  exact command for the Variant.
- Variant 1 is the content as it was first played, so the Exercise reads the
  same on a first Attempt.
- Vary what the learner must get right, not only the name: the image tag, a
  replica count, verbs, a label or taint, a ConfigMap key and value, a schedule,
  a host or port. A rename alone is a one-word edit of the old command. Keep
  related values together in one Variant (the image a rolling update starts
  from and the one it moves to).
- `cleanup` runs with the previous Variant's values before the next one's
  `setup`, so it must remove this Variant's objects, including cluster-scoped
  changes such as a node label or taint, by their Variant key.
- The content tests report a placeholder no Variant defines, a value no part
  of the Exercise uses, a single Variant, a check `name` or `namespace` that
  isn't a valid Kubernetes name, and a stray go-template `{{word}}`.

### Self-contained Exercises and cleanup

Any Exercise must be passable on its own, in any order, so that Reattempt
and Track reset work everywhere (Exercises are still presented in order).
Two rules follow:

- **`setup` creates whatever the Exercise depends on.** If an Exercise works
  on a Deployment, Service, ServiceAccount, etc. that another Exercise has
  the learner create, its `setup` creates that prerequisite itself — never
  rely on resources another Exercise left behind, and never pre-create the
  thing the learner is supposed to create. Make setup commands idempotent so
  they leave an existing resource alone, e.g.
  `kubectl create deployment web --image=nginx:1.25 -n game-lab 2>/dev/null || true`.
  Say in the prompt that the prerequisite has been created for the learner
  rather than pointing at "the previous exercise".
- **Every Exercise declares cleanup.** An Exercise that creates or changes
  cluster resources lists `cleanup` commands that return the cluster to its
  starting state — including anything its `setup` created, and anything that
  would block deleting those (e.g. a Pod still using a PVC). Use
  `--ignore-not-found` so cleanup is safe to run twice. An Exercise that only
  reads cluster state declares that explicitly:

  ```yaml
  cleanup: none
  ```

### Linking to the docs

An Exercise can link the section of the official docs it practises, with a
`docs:` field. The CKA and CKAD exams let candidates use kubernetes.io/docs,
so practise finding the answer there. Link the section, not the portal:

```yaml
  docs:
    - title: "Creating a Deployment"
      url: https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#creating-a-deployment
```

The Exercise screen shows each link under the prompt: the title is a
clickable link where the terminal supports it, and the URL follows it so it
can be copied. `title` is optional (the URL is shown when it's left out).
Only `url` and `title` are allowed. The content tests check that:

- the URL is `https://` and on `https://kubernetes.io/docs/` or
  `https://docs.k0sproject.io/`;
- it isn't a portal page (`/docs/`, `/docs/home/` or the k0s home page),
  and a kubernetes.io link has a `#anchor` naming the section.

Links also need to still work. The link check fetches every docs link in
`content/` and confirms its `#anchor` is on the page. It needs the network,
so it's off by default:

```bash
K8S_QUEST_CHECK_LINKS=1 python -m pytest tests/test_docs_links.py
```

### Adding a Track

A Track is a folder under `content/`; no Python changes are needed. Create
`content/<track>/track.yaml`:

```yaml
name: Troubleshooting             # shown in the main menu
description: Diagnose and fix broken clusters
follows_exam: false               # true for a certification exam's Track (default false)
```

then add one file per Domain beside it:

```yaml
id: ts-01-workloads               # Domain ids sort the Domain menu
title: "Broken workloads"
exam_weight: 20                   # only in a Track with follows_exam: true, and required there
competencies:
  - id: ts-01-crashloops
    title: "Diagnose CrashLoopBackOff"
    exercises: [...]
```

Tracks appear in the main menu in folder-name order. The tests fail if a
Track folder has no `track.yaml` or no Domains, or if `exam_weight` is
missing from a Domain in a Track that follows an exam (or present in one that
doesn't).

### Adding a Reward

Rewards are pixel-art Scenes, one YAML file each under `rewards/`; no Python
changes are needed. Each file name starts with its Chapter number
(`001_wizard_spell.yaml` is Chapter 1), which sets its place in the Story;
the Story needs one Chapter per Exercise. Draw a new Scene with all three
Endings (`big`, `moderate`, `poor`), following the pixel-art guideline, copyright rule and file format in
[`rewards/README.md`](rewards/README.md), and watch it with
`python scripts/preview_rewards.py --name <scene>`;
`python scripts/preview_rewards.py --status` lists the Chapters and how many
more are needed. The tests check every Scene against the canvas, palette and
length limits.

Launch teasers work the same way, in `rewards/teasers/`, except that a
teaser has just `frames:` (no Endings, no Chapter number) and runs about 2
seconds; preview and review them with `--pool teasers` (see "Pools" in
[`rewards/README.md`](rewards/README.md)). Milestone celebrations are Pools
too: Competency celebrations in `rewards/celebrations/` (`--pool
celebrations`) and Track finales in `rewards/finales/` (`--pool finales`).

### Available check types (in `game/validator.py`)

Every check has a `type`; the other fields it takes are listed below. The
content test reports a check missing a required field, or using a field its
type doesn't take (most likely a typo, e.g. `expect:` for `expected:`).
Every check inspects the live cluster: there is no check the learner passes
by saying they did the work, so if a lab can't show the result in cluster
state, design the Exercise so it can, or leave it out. The one check that
asks the learner something, `answer`, is for look-ups: a question only
running a command can answer, graded against the cluster.

| type | required fields | optional fields | purpose |
|------|-----------------|-----------------|---------|
| `resource_exists` | `kind`, `name` | `namespace` | does a named resource exist? |
| `resource_not_exists` | `kind`, `name` | `namespace` | is a named resource absent? |
| `jsonpath_equals` | `kind`, `name`, `jsonpath`, `expected` | `namespace` | a field, via a kubectl-style `{.a.b[0].c}` path, equals `expected` (compared as text too) |
| `jsonpath_contains` | `kind`, `name`, `jsonpath`, `expected` | `namespace` | a field (string or list) contains `expected` |
| `jsonpath_gte` | `kind`, `name`, `jsonpath`, `expected` | `namespace` | a numeric field is at least `expected` |
| `field_absent` | `kind`, `name`, `jsonpath` | `namespace` | assert a field was intentionally left unset |
| `pod_running` | `name` | `namespace` (default `default`) | Pod phase is `Running` |
| `replica_count` | `kind`, `name`, `expected` | `namespace` (default `default`) | a Deployment/ReplicaSet/StatefulSet has `expected` ready replicas |
| `label_exists` | `kind`, `name`, `key` | `namespace`, `value` | a label is present, with an exact `value` if given |
| `annotation_exists` | `kind`, `name`, `key` | `namespace` | an annotation is present |
| `container_image` | `kind`, `name`, `expected` | `namespace`, `container`, `match` | a (possibly named) container uses exactly the `expected` image reference; add `match: contains` to accept any image containing the string |
| `container_resources` | `kind`, `name`, `resource_name`, `expected` | `namespace`, `container`, `resource_type` | a container declares a specific request/limit (`resource_type` is `requests`, the default, or `limits`) |
| `command_output_contains` | `command`, `expected` | | run any shell command (e.g. `kubectl auth can-i ...`) and substring-match the output — the escape hatch for anything the structured checks don't cover |
| `command_output_not_contains` | `command`, `expected` | | run a shell command and assert its output omits `expected` |
| `answer` | `question` | `expected`, `command`, `accept` | ask the learner `question` when they press `c`, and grade the reply: trimmed, case-insensitive, whitespace runs collapsed. Give exactly one of `expected` (a fixed answer) or `command` (a shell command whose trimmed output is the right answer, so it's computed from live state); `accept` lists other accepted answers. A wrong reply doesn't reveal the answer; a `command` that fails or prints nothing fails the check as a cluster problem. Asked once per check, after the Exercise's other checks, and only while they pass. Use it for look-ups with nothing to leave behind: don't make the answer guessable (e.g. have setup give a Pod a generated hostname) |

Adding a brand-new check type is a ~10-line method in `validator.py` named
`_check_<your_type>`; it's auto-discovered by name, no registration needed.
Declare the fields it reads with `@declares_fields(required=(...), optional=(...))`
right above it, add a row to the table above, and add a matching
`test_<your_type>` to `tests/test_validator.py` — the test suite fails until
every check type declares its fields, is documented here, and has a test.

## Running the tests

The tests need no cluster or kubeconfig:

```bash
pip install -r requirements-dev.txt
python -m pytest
```

They check that every Track and Exercise in `content/` is well-formed (each
Track has a `track.yaml` and Domains, Exercise ids are unique across Tracks,
exactly four hints, at least one check, only known check types with their
required fields and no unknown ones, either
cleanup commands or `cleanup: none`, and no manifest or command sequence
folded onto one line), that every check type grades correctly
against a fake cluster, and that every Scene under `rewards/` (Rewards,
Launch teasers and Milestone celebrations) follows the pixel-art guideline. Run them after editing content or art.

## What's included vs. what you might add

This ships with a solid, representative set of exercises across every official
CKA and CKAD domain — enough to actually drill the muscle memory for each
competency — but it isn't an exhaustive 1:1 replica of every possible exam
scenario. Because content is just YAML, it's meant to be extended: add more
exercises per competency, harder variations, or entirely new competencies (e.g.
Gateway API, Helm chart authoring, PodDisruptionBudgets) as you find gaps in
your own prep.
