"""Loads Tracks out of content/: each folder is a Track, described by its
track.yaml, and every other *.yaml file in it is one of its Domains."""
import os
import re
from typing import Dict, List, Set

import yaml

from .models import HINT_LADDER, Competency, Domain, DocLink, Exercise, Track
from .validator import check_fields, known_check_types

HINT_LADDER_LENGTH = len(HINT_LADDER)
TRACK_METADATA_FILE = "track.yaml"
NO_CLEANUP = "none"  # 'cleanup: none' declares an Exercise that only reads cluster state


def load_domain(path: str) -> Domain:
    with open(path, "r") as f:
        text = f.read()
    data = yaml.safe_load(text)
    folded = _folded_hints(yaml.compose(text))

    competencies = []
    for comp in data.get("competencies", []):
        exercises = []
        for e in comp.get("exercises", []):
            cleanup = e.get("cleanup") or []
            needs_no_cleanup = cleanup == NO_CLEANUP
            if needs_no_cleanup:
                cleanup = []
            elif isinstance(cleanup, str):
                raise ValueError(f"{e['id']}: cleanup must be a list of commands or '{NO_CLEANUP}', not {cleanup!r}")
            exercises.append(
                Exercise(
                    id=e["id"],
                    prompt=e["prompt"].strip(),
                    checks=e.get("checks", []),
                    hints=e.get("hints", []) or [],
                    setup=e.get("setup", []) or [],
                    cleanup=cleanup,
                    exam_tip=(e.get("exam_tip") or "").strip(),
                    needs_no_cleanup=needs_no_cleanup,
                    folded_hints=folded.get(e["id"], []),
                    variants=e.get("variants") or [],
                    docs=[DocLink(url=d.get("url", ""), title=(d.get("title") or "").strip()) for d in e.get("docs") or []],
                )
            )
        competencies.append(Competency(id=comp["id"], title=comp["title"], exercises=exercises))

    return Domain(
        id=data["id"],
        title=data["title"],
        competencies=competencies,
        exam_weight=data.get("exam_weight"),
    )


def _folded_hints(root) -> Dict[str, List[int]]:
    """Which hints (numbered from 1) each Exercise wrote as a folded '>'
    scalar, read from the YAML node tree since parsing loses the style."""
    def value(mapping, key):
        if isinstance(mapping, yaml.MappingNode):
            for k, v in mapping.value:
                if k.value == key:
                    return v
        return None

    folded: Dict[str, List[int]] = {}
    for comp in getattr(value(root, "competencies"), "value", []):
        for ex in getattr(value(comp, "exercises"), "value", []):
            hints, ex_id = value(ex, "hints"), value(ex, "id")
            numbers = [n for n, h in enumerate(getattr(hints, "value", []), 1) if getattr(h, "style", None) == ">"]
            if numbers and ex_id is not None:
                folded[ex_id.value] = numbers
    return folded


def load_track(track_dir: str) -> Track:
    """Load one Track folder: its metadata file plus every Domain file beside it."""
    metadata_path = os.path.join(track_dir, TRACK_METADATA_FILE)
    if not os.path.isfile(metadata_path):
        raise RuntimeError(f"Track folder {track_dir} has no {TRACK_METADATA_FILE}")
    try:
        with open(metadata_path, "r") as f:
            metadata = yaml.safe_load(f) or {}
        track = Track(
            id=os.path.basename(os.path.normpath(track_dir)),
            name=metadata["name"],
            description=(metadata.get("description") or "").strip(),
            follows_exam=bool(metadata.get("follows_exam", False)),
        )
    except Exception as e:  # noqa: BLE001 - surfacing bad content files is useful
        raise RuntimeError(f"Failed to load content file {metadata_path}: {e}") from e

    for fname in sorted(os.listdir(track_dir)):
        if fname == TRACK_METADATA_FILE or not fname.endswith((".yaml", ".yml")):
            continue
        path = os.path.join(track_dir, fname)
        try:
            track.domains.append(load_domain(path))
        except Exception as e:  # noqa: BLE001 - surfacing bad content files is useful
            raise RuntimeError(f"Failed to load content file {path}: {e}") from e
    track.domains.sort(key=lambda d: d.id)
    return track


def load_all_tracks(content_dir: str) -> List[Track]:
    """Load every Track folder in content_dir, ordered by folder name."""
    tracks = []
    for fname in sorted(os.listdir(content_dir)):
        path = os.path.join(content_dir, fname)
        if os.path.isdir(path) and not fname.startswith((".", "_")):
            tracks.append(load_track(path))
    return tracks


def find_content_problems(tracks: List[Track]) -> List[str]:
    """Return a human-readable description of every problem in the loaded
    content, or an empty list if it's all well-formed."""
    check_types = known_check_types()
    problems = []
    seen = set()  # across every Track, since Progress is keyed by Exercise id
    for track in tracks:
        if not track.domains:
            problems.append(f"{track.id}: Track has no Domains")
        for domain in track.domains:
            if track.follows_exam and domain.exam_weight is None:
                problems.append(f"{domain.id}: has no exam_weight, but its Track follows an exam")
            if not track.follows_exam and domain.exam_weight is not None:
                problems.append(f"{domain.id}: has an exam_weight, but its Track doesn't follow an exam")
            if not domain.competencies:
                problems.append(f"{domain.id}: has no Competencies (check it uses 'competencies:' and 'exercises:')")
            for exercise in domain.all_exercises():
                if exercise.id in seen:
                    problems.append(f"{exercise.id}: id is used by more than one Exercise")
                seen.add(exercise.id)
                if exercise.id.startswith("_"):
                    # the progress file keeps its own keys (e.g. "_story") beside Exercise ids
                    problems.append(f"{exercise.id}: ids starting with '_' are reserved")
                if not exercise.prompt.strip():
                    problems.append(f"{exercise.id}: has an empty prompt")
                if len(exercise.hints) != HINT_LADDER_LENGTH:
                    problems.append(f"{exercise.id}: has {len(exercise.hints)} hints, expected {HINT_LADDER_LENGTH} (the Hint ladder)")
                if not exercise.checks:
                    problems.append(f"{exercise.id}: has no checks, so it can never be graded")
                if not exercise.cleanup and not exercise.needs_no_cleanup:
                    problems.append(
                        f"{exercise.id}: declares no cleanup (list cleanup commands, "
                        "or 'cleanup: none' if it only reads cluster state)"
                    )
                for check in exercise.checks:
                    problems.extend(_check_problems(exercise.id, check, check_types))
                problems.extend(_folded_text_problems(exercise))
                problems.extend(_variant_problems(exercise))
    return problems


# What Kubernetes accepts as an object's name (a DNS subdomain).
K8S_NAME = re.compile(r"[a-z0-9]([-a-z0-9.]*[a-z0-9])?")


def _variant_problems(exercise: Exercise) -> List[str]:
    """Each Variant fills in every {{placeholder}} the Exercise uses, sets
    nothing else, and names objects as Kubernetes allows (docs/adr/0003)."""
    used = exercise.placeholders()
    if not exercise.variants:
        return [f"{exercise.id}: uses {{{{{name}}}}}, but has no Variants to fill it in" for name in sorted(used)]
    problems = []
    if len(exercise.variants) == 1:
        problems.append(f"{exercise.id}: has only one Variant; a Reattempt needs at least two")
    for number, values in enumerate(exercise.variants, start=1):
        for name in sorted(used - set(values)):
            problems.append(f"{exercise.id}: Variant {number} has no value for {{{{{name}}}}}")
        for name in sorted(set(values) - used):
            problems.append(f"{exercise.id}: Variant {number} sets '{name}', which the Exercise never uses")
        for check in exercise.for_variant(number - 1).checks:
            for field_name in ("name", "namespace"):
                value = check.get(field_name)
                if isinstance(value, str) and "{{" not in value and not K8S_NAME.fullmatch(value):
                    problems.append(
                        f"{exercise.id}: Variant {number}'s check {field_name} '{value}' isn't a valid Kubernetes name "
                        "(lowercase letters, digits, '-' and '.')"
                    )
    return problems


# A YAML folded scalar ('>') joins lines with spaces, mangling a manifest or a
# command sequence onto one line; a literal block ('|') keeps it as written.
# Hints are checked by their YAML style instead (see _folded_hints). Setup and
# cleanup commands may legitimately fold one long command, so for those spot
# the damage in the text itself. On any one line of a command, report:
#   - a manifest's 'apiVersion:' followed by 'kind:' or 'metadata:' (folded
#     manifests lose the breaks between their top-level keys);
#   - a heredoc start ('<<EOF') followed by anything but a shell operator,
#     since its body must start on the next line;
#   - two 'kubectl' commands with no '&&', '||', ';', '|' or '$(' between
#     them, i.e. one command run on into the next. The run must also carry a
#     flag (' -n', ' --image', ...) so a sentence that merely mentions two
#     kubectl subcommands isn't mistaken for one.
# A long single command or sentence wrapped with '>' for readability folds
# into a correct line and isn't reported. A '#' comment is ignored for the
# last rule, since it may mention kubectl.
_FOLDED_MANIFEST = re.compile(r"\bapiVersion:.*\b(kind|metadata):")
_HEREDOC_START = re.compile(r"<<-?\s*['\"]?\w+['\"]?(?P<rest>.*)")
_SHELL_OPERATOR = re.compile(r"\s*($|[|&;>)])")
_COMMAND_SEPARATOR = re.compile(r"&&|\|\||;|\||\$\(")
_KUBECTL = re.compile(r"(^|\s)kubectl\s")
_FLAG = re.compile(r"\s--?[A-Za-z]")


def _looks_folded(text: str) -> bool:
    for line in text.splitlines():
        if _FOLDED_MANIFEST.search(line):
            return True
        heredoc = _HEREDOC_START.search(line)
        if heredoc and not _SHELL_OPERATOR.match(heredoc.group("rest")):
            return True
        command = line.split(" #", 1)[0]
        for part in _COMMAND_SEPARATOR.split(command):
            if len(_KUBECTL.findall(part)) > 1 and _FLAG.search(part):
                return True
    return False


def _folded_text_problems(exercise: Exercise) -> List[str]:
    """Hints written with a folded '>' scalar (always a mistake: it joins a
    hint's lines), and setup or cleanup commands that look like a manifest or
    command sequence folded onto one line (a long single command may be
    folded for readability, so those are judged by their text)."""
    problems = [
        f"{exercise.id}: hint {n} is written with '>', which joins its lines into one; "
        "write it with '|' or as a single line"
        for n in exercise.folded_hints
    ]
    texts = [(f"setup command {n}", cmd) for n, cmd in enumerate(exercise.setup, 1)]
    texts += [(f"cleanup command {n}", cmd) for n, cmd in enumerate(exercise.cleanup, 1)]
    return problems + [
        f"{exercise.id}: {where} looks like a manifest or command sequence folded onto one line "
        "(write it with '|', not '>')"
        for where, text in texts
        if isinstance(text, str) and _looks_folded(text)
    ]


def _check_problems(exercise_id: str, check: dict, check_types: Set[str]) -> List[str]:
    """Problems with one check: an unknown type, a missing required field, or
    a field its type doesn't declare (most likely a typo)."""
    ctype = check.get("type")
    if ctype not in check_types:
        return [f"{exercise_id}: unknown check type {ctype!r}"]
    required, optional = check_fields(ctype)
    problems = [f"{exercise_id}: {ctype} check is missing required field {field!r}"
                for field in required if field not in check]
    declared = {"type", *required, *optional}
    problems += [f"{exercise_id}: {ctype} check has unknown field {field!r}"
                 for field in check if field not in declared]
    if ctype == "answer" and ("expected" in check) == ("command" in check):
        problems.append(f"{exercise_id}: answer check needs exactly one of 'expected' and 'command'")
    return problems
