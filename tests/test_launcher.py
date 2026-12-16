"""The launcher, k8s-quest.py, started without the game's venv activated.

Each test copies the launcher into a temporary checkout whose
.venv/bin/python is a stub that records how it was run, then starts the
launcher with the Python running the tests, as `python3 k8s-quest.py` would.
"""
import os
import shutil
import stat
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the game runs on macOS, Linux and WSL")

STUB_VENV_PYTHON = """#!/bin/sh
printf '%s\\n' "$@" > "$(dirname "$0")/../ran-with"
"""


@pytest.fixture
def checkout(tmp_path):
    repo = tmp_path / "k8s-quest"
    repo.mkdir()
    shutil.copy(os.path.join(ROOT, "k8s-quest.py"), repo / "k8s-quest.py")
    return repo


def make_venv(repo):
    python = repo / ".venv" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text(STUB_VENV_PYTHON)
    python.chmod(python.stat().st_mode | stat.S_IEXEC)


def ran_with(repo):
    return (repo / ".venv" / "ran-with").read_text().splitlines()


def launch(path, *args, cwd):
    return subprocess.run([sys.executable, str(path), *args], cwd=cwd, capture_output=True, text=True, timeout=30)


def test_the_launcher_runs_itself_again_with_the_checkouts_venv(checkout, tmp_path):
    make_venv(checkout)

    result = launch(checkout / "k8s-quest.py", "status", "--track", "cka", cwd=tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    assert ran_with(checkout) == [str(checkout / "k8s-quest.py"), "status", "--track", "cka"]


def test_a_link_to_the_launcher_finds_the_checkout_it_points_at(checkout, tmp_path):
    make_venv(checkout)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    os.symlink(checkout / "k8s-quest.py", bin_dir / "k8s-quest")

    result = launch(bin_dir / "k8s-quest", "--version", cwd=tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    assert ran_with(checkout) == [str(checkout / "k8s-quest.py"), "--version"]


def test_a_checkout_without_a_venv_says_to_run_setup(checkout, tmp_path):
    result = launch(checkout / "k8s-quest.py", cwd=tmp_path)

    assert result.returncode != 0
    assert "./setup.sh" in result.stdout + result.stderr


def test_the_launcher_starts_the_game_once_it_runs_in_the_venv(checkout, tmp_path):
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(checkout / ".venv")], check=True)
    game = checkout / "game"
    game.mkdir()
    (game / "__init__.py").write_text("")
    (game / "cli.py").write_text("import sys\n\ndef main():\n    print('game started in', sys.prefix)\n")

    result = launch(checkout / "k8s-quest.py", cwd=tmp_path)

    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.strip() == f"game started in {checkout / '.venv'}"
