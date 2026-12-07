"""The GitHub Pages test drive marks the pages by replacing their <html> tag."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TAG = '<html lang="en">'


@pytest.mark.parametrize("page", ["index.html", "print.html"])
def test_the_tag_the_pages_workflow_replaces_is_there_once(page: str) -> None:
    assert (ROOT / "site" / page).read_text(encoding="utf-8").count(TAG) == 1
    workflow = (ROOT / ".github" / "workflows" / "pages.yml").read_text(encoding="utf-8")
    assert TAG.replace('"', '\\"') in workflow
