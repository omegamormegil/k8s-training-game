"""Optional link check: every docs link in content/ must load (HTTP 200) and
its #anchor must exist on the page. It needs the network, so it only runs
with K8S_QUEST_CHECK_LINKS=1:

    K8S_QUEST_CHECK_LINKS=1 python -m pytest tests/test_docs_links.py
"""
import os
import re
import urllib.error
import urllib.request
from typing import Dict, List, Optional, Tuple
from urllib.parse import unquote, urldefrag

import pytest

from game.content_loader import load_all_tracks

CONTENT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "content")
CHECK_ENV = "K8S_QUEST_CHECK_LINKS"
USER_AGENT = "k8s-quest-link-check/1.0 (+https://github.com/omegamormegil/k8s-training-game)"
TIMEOUT_SECONDS = 30


def anchor_exists(html: str, anchor: str) -> bool:
    """True if the page has an element whose id is the anchor, quoted or bare."""
    anchor = re.escape(unquote(anchor))
    return re.search(rf"(?<![\w-])id\s*=\s*(?:\"{anchor}\"|'{anchor}'|{anchor}(?=[\s>/]))", html) is not None


def fetch(url: str) -> Tuple[Optional[int], str]:
    """The HTTP status and body of a page, or (None, reason) if it couldn't be reached."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return response.status, response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except (urllib.error.URLError, OSError) as e:
        return None, str(e)


@pytest.mark.parametrize(
    "snippet, anchor, found",
    [
        ('<h2 id="creating-a-deployment">', "creating-a-deployment", True),
        ("<h2 id=creating-a-deployment>", "creating-a-deployment", True),
        ("<h2 id='creating-a-deployment'>", "creating-a-deployment", True),
        ('<h2 id="creating-a-deployment-2">', "creating-a-deployment", False),
        ('<div data-id="creating-a-deployment">', "creating-a-deployment", False),
        ('<a name="creating-a-deployment">', "creating-a-deployment", False),
        ('<h2 id="creating-a-deployment">', "creating-a-deployment-2", False),
        ('<h2 id="a b">', "a%20b", True),
    ],
)
def test_anchor_is_found_only_as_an_element_id(snippet, anchor, found):
    assert anchor_exists(f"<html><body>{snippet}</body></html>", anchor) is found


@pytest.mark.skipif(os.environ.get(CHECK_ENV) != "1", reason=f"set {CHECK_ENV}=1 to fetch the docs links (needs network)")
def test_every_docs_link_loads_and_its_anchor_exists():
    # Each page is fetched once, however many Exercises link to it
    pages: Dict[str, Tuple[Optional[int], str]] = {}
    failures: List[str] = []
    for track in load_all_tracks(CONTENT_DIR):
        for exercise in track.all_exercises():
            for link in exercise.docs:
                page, anchor = urldefrag(link.url)
                if page not in pages:
                    pages[page] = fetch(page)
                status, body = pages[page]
                if status != 200:
                    failures.append(f"{exercise.id}: {link.url} returned {status or body}")
                elif anchor and not anchor_exists(body, anchor):
                    failures.append(f"{exercise.id}: {link.url} has no element with id {anchor!r}")
    assert failures == [], "broken docs links:\n" + "\n".join(failures)
