"""The command line, as a learner runs it."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_version_names_the_product():
    result = subprocess.run([sys.executable, "k8s-quest.py", "--version"], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0
    assert result.stdout.startswith("k8s-quest ")


def test_animations_can_be_turned_off():
    result = subprocess.run([sys.executable, "k8s-quest.py", "--help"], cwd=ROOT, capture_output=True, text=True)
    assert result.returncode == 0
    assert "--no-animations" in result.stdout
