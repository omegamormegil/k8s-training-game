"""The "How to play" screen: shown before the main menu until the learner
opens an Exercise, and on `?` from the main menu after that."""
import os
from types import SimpleNamespace

from game import cli, ui
from game.progress import ProgressTracker
from tests.test_review import played, rendered, run_main_menu


def test_a_new_player_sees_how_to_play_before_the_main_menu(tmp_path, monkeypatch):
    progress = ProgressTracker(str(tmp_path / "progress.json"))

    opened = run_main_menu(monkeypatch, "", "1", "q", progress=progress)

    assert opened == ["how to play", "cka"]


def test_a_player_who_has_opened_an_exercise_goes_straight_to_the_main_menu(tmp_path, monkeypatch):
    progress = ProgressTracker(str(tmp_path / "progress.json"))
    progress.start_attempt("cka-3")

    assert run_main_menu(monkeypatch, "1", "q", progress=progress) == ["cka"]


def test_question_mark_on_the_main_menu_shows_how_to_play_again(tmp_path, monkeypatch):
    progress = played(ProgressTracker(str(tmp_path / "progress.json")))

    assert run_main_menu(monkeypatch, "?", "", "q", progress=progress) == ["how to play"]


def show_how_to_play(monkeypatch, kubeconfig):
    monkeypatch.setattr(ui, "prompt", lambda *_a, **_k: "")
    monkeypatch.setattr(ui, "clear", lambda: None)
    return rendered(monkeypatch, lambda: cli.show_how_to_play(SimpleNamespace(kubeconfig=kubeconfig)))


def test_how_to_play_says_where_to_type_kubectl_and_how_to_point_it_at_the_games_cluster(monkeypatch):
    text = show_how_to_play(monkeypatch, os.path.expanduser("~/.kube/k8s-quest.config"))

    assert "Keep the game open in this terminal" in text
    assert "another terminal" in text
    assert "export KUBECONFIG=$HOME/.kube/k8s-quest.config" in text
    assert "press c to check" in text


def test_how_to_play_names_the_kubeconfig_the_game_plays_against(monkeypatch):
    # An install from before 1.3 still uses ~/.kube/k0s.config
    text = show_how_to_play(monkeypatch, os.path.expanduser("~/.kube/k0s.config"))

    assert "export KUBECONFIG=$HOME/.kube/k0s.config" in text
