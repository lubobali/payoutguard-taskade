"""The public docs a recruiter reads: every image and local link must resolve, and no real emails may leak."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_DOCS = ["README.md", "FIELD_NOTES.md"]
LINK = re.compile(r"\]\(([^)#\s]+)")


def _local_targets(doc: str) -> list[str]:
    text = (ROOT / doc).read_text()
    return [t for t in LINK.findall(text) if not t.startswith(("http://", "https://", "mailto:"))]


def test_public_docs_exist():
    for doc in PUBLIC_DOCS:
        assert (ROOT / doc).is_file(), doc


def test_every_local_link_and_image_resolves():
    missing = [(doc, t) for doc in PUBLIC_DOCS for t in _local_targets(doc) if not (ROOT / t).exists()]
    assert missing == []


def test_readme_shows_all_screenshots():
    images = sorted(p.name for p in (ROOT / "docs" / "img").iterdir() if p.suffix in {".png", ".jpg"})
    used = {Path(t).name for t in _local_targets("README.md")}
    assert images, "no screenshots"
    assert [i for i in images if i not in used] == []


def test_readme_has_architecture_diagram():
    assert "```mermaid" in (ROOT / "README.md").read_text()


def test_no_real_email_domains_in_public_docs():
    email = re.compile(r"[\w.+-]+@([\w-]+\.)+[a-z]{2,}", re.I)
    allowed = ("example", "anthropic.com")
    for doc in PUBLIC_DOCS:
        found = [m.group(0) for m in email.finditer((ROOT / doc).read_text())]
        bad = [e for e in found if not any(a in e for a in allowed)]
        assert bad == [], (doc, bad)
