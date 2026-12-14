"""Tracked outputs, results, figures, contributions and presentation files hold no FLORES+ text.

Chinese may appear there only as text from the team-authored diagnostics in data/diagnostics/*.jsonl,
plus the one language-name label in LANGUAGE_LABELS.
A failure names the file, the length of each foreign CJK run and a SHA-256 prefix of it, never the run itself.
"""

from __future__ import annotations

import hashlib
import html
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCANNED_DIRS = ("outputs", "results", "figures", "contributions", "presentation")
BINARY_SUFFIXES = frozenset({".png", ".pptx", ".pdf"})
DECK = ROOT / "presentation" / "CH2TR_Presentation.pptx"
CJK_RUN = re.compile(r"[\u3000-\u303f\u3400-\u9fff\uff00-\uffef]+")
SLIDE_PART = re.compile(r"ppt/(?:slides|notesSlides)/[^/]+\.xml")
PARAGRAPH_END = re.compile(r"</a:p>|<a:br\b[^>]*>")
XML_TAG = re.compile(r"<[^>]*>")
HASH_PREFIX_CHARS = 12
# The language name "Chinese" that labels the language pair on the title slide: a word, not sentence text.
LANGUAGE_LABELS = frozenset({chr(0x4E2D) + chr(0x6587)})


def diagnostics_text(root: Path = ROOT) -> str:
    """The team-authored diagnostics, joined by newlines so that no run spans two files."""
    paths = sorted((root / "data" / "diagnostics").glob("*.jsonl"))
    assert paths, "no team diagnostics under data/diagnostics"
    return "\n".join(p.read_text(encoding="utf-8") for p in paths)


def foreign_runs(name: str, text: str, allowed: str) -> list[str]:
    """Describe each CJK run of `text` that `allowed` does not contain, by length and SHA-256 prefix only."""
    return [f"{name}: CJK run of length {len(run)}, "
            f"sha256 {hashlib.sha256(run.encode('utf-8')).hexdigest()[:HASH_PREFIX_CHARS]}"
            for run in CJK_RUN.findall(text) if run not in allowed and run not in LANGUAGE_LABELS]


def foreign_in_files(root: Path, names: list[str], allowed: str) -> list[str]:
    """Foreign CJK runs in the text files among `names` (relative to `root`); binary suffixes are skipped."""
    paths = [(n, root / n) for n in names if Path(n).suffix not in BINARY_SUFFIXES]
    return [line for n, p in paths if p.is_file() for line in foreign_runs(n, p.read_text(encoding="utf-8"), allowed)]


def deck_text(path: Path) -> str:
    """Text of every slide and speaker-notes part: one line per paragraph or line break, XML character references decoded."""
    with zipfile.ZipFile(path) as deck:
        parts = sorted(n for n in deck.namelist() if SLIDE_PART.fullmatch(n))
        assert parts, f"{path.name} has no slide parts"
        xml = "\n".join(deck.read(n).decode("utf-8") for n in parts)
    return html.unescape(XML_TAG.sub("", PARAGRAPH_END.sub("\n", xml)))


def tracked_files(root: Path = ROOT) -> list[str]:
    """Files git tracks under SCANNED_DIRS; skips the test where git is missing or `root` is no checkout."""
    if shutil.which("git") is None:
        pytest.skip("git not installed")
    top = subprocess.run(["git", "-C", str(root), "rev-parse", "--show-toplevel"],
                         capture_output=True, encoding="utf-8", check=False)
    if top.returncode != 0 or Path(top.stdout.strip()).resolve() != root.resolve():
        pytest.skip("not a git checkout")
    listed = subprocess.run(["git", "-C", str(root), "ls-files", "-z", "--", *SCANNED_DIRS],
                            capture_output=True, check=True)
    return [n for n in listed.stdout.decode("utf-8").split("\0") if n]


def _described(name: str, run: str) -> str:
    return f"{name}: CJK run of length {len(run)}, sha256 {hashlib.sha256(run.encode('utf-8')).hexdigest()[:HASH_PREFIX_CHARS]}"


def test_tracked_text_files_quote_chinese_only_from_team_diagnostics() -> None:
    names = tracked_files()
    assert names, "git tracks no files under " + ", ".join(SCANNED_DIRS)
    foreign = foreign_in_files(ROOT, names, diagnostics_text())
    assert foreign == [], "\n".join(foreign)


def test_deck_slides_and_notes_quote_chinese_only_from_team_diagnostics() -> None:
    foreign = foreign_runs(DECK.relative_to(ROOT).as_posix(), deck_text(DECK), diagnostics_text())
    assert foreign == [], "\n".join(foreign)


def test_a_run_absent_from_the_diagnostics_is_flagged_by_length_and_hash(tmp_path: Path) -> None:
    allowed = diagnostics_text()
    foreign = chr(0x3400) + chr(0x9FFF)  # the two ends of the ideograph range
    team_run = CJK_RUN.findall(allowed)[0]
    assert foreign not in allowed
    files = {"outputs/note.md": f"a {team_run} b {foreign} c", "results/ok.json": f'{{"x": "{team_run}"}}',
             "figures/plot.png": foreign, "presentation/deck.pptx": foreign, "contributions/paper.pdf": foreign,
             "figures/chart.svg": foreign, "results/table.csv": foreign}
    for name, text in files.items():
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_text(text, encoding="utf-8")
    flagged = foreign_in_files(tmp_path, list(files), allowed)
    assert flagged == [_described(n, foreign) for n in ("outputs/note.md", "figures/chart.svg", "results/table.csv")]
    assert foreign not in flagged[0]


@pytest.mark.parametrize(("code_point", "is_cjk"), [
    (0x3000, True), (0x303F, True), (0x3400, True), (0x9FFF, True), (0xFF00, True), (0xFFEF, True),
    (0x2FFF, False), (0x3040, False), (0x33FF, False), (0xA000, False), (0xFEFF, False), (0xFFF0, False)])
def test_every_character_of_the_stated_ranges_counts_as_cjk(code_point: int, is_cjk: bool) -> None:
    run = chr(code_point)
    assert foreign_runs("f.md", f"x{run}y", allowed="") == ([_described("f.md", run)] if is_cjk else [])


def test_only_the_exact_language_label_is_exempt() -> None:
    label = chr(0x4E2D) + chr(0x6587)
    assert foreign_runs("f.md", f"{label} -> TR", allowed="") == []
    assert LANGUAGE_LABELS == frozenset({label})
    assert foreign_runs("f.md", label + chr(0x4E00), allowed="") == [_described("f.md", label + chr(0x4E00))]
    assert foreign_runs("f.md", chr(0x4E2D), allowed="") == [_described("f.md", chr(0x4E2D))]


def test_one_run_mixes_ideographs_punctuation_and_fullwidth_characters() -> None:
    run = chr(0x4E00) + chr(0x3002) + chr(0xFF0C)
    assert foreign_runs("f.md", f"x{run}y", allowed="") == [_described("f.md", run)]


def test_deck_text_joins_a_paragraph_splits_paragraphs_and_reads_notes(tmp_path: Path) -> None:
    a, b, c, d, e = (chr(0x3400 + i) for i in range(5))
    deck = tmp_path / "deck.pptx"
    with zipfile.ZipFile(deck, "w") as z:
        z.writestr("ppt/slides/slide1.xml", f"<p:sld><a:p><a:r><a:t>{a}</a:t></a:r><a:r><a:t>{b}</a:t></a:r></a:p>"
                   f"<a:p><a:r><a:t>{c}</a:t></a:r><a:br/><a:r><a:t>{e}</a:t></a:r></a:p></p:sld>")
        z.writestr("ppt/notesSlides/notesSlide1.xml", f"<p:notes><a:p><a:t>&#x{ord(d):X};</a:t></a:p></p:notes>")
    assert sorted(CJK_RUN.findall(deck_text(deck))) == sorted([a + b, c, d, e])


def test_listing_skips_where_git_is_missing_or_the_folder_is_no_checkout(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(pytest.skip.Exception):
        tracked_files(tmp_path)
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    with pytest.raises(pytest.skip.Exception):
        tracked_files(ROOT)
