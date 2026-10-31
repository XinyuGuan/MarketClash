"""Builds the report as Markdown with its appendices filled in, and as Word (pandoc).

The report's Markdown keeps two marker lines that this script expands:
- `<!-- SOURCE-LISTINGS -->`: the full source of the files in LISTINGS;
- `<!-- CORE-DIFFS -->`: the fork's changes to CodeClash core, as diffs from git.

    uv run python marketclash/doc/report/build_report.py marketclash/doc/report/report.md \\
        --full-md /tmp/report-full.md --docx marketclash/doc/report/report.docx

Needs pandoc on the PATH. Figures are found relative to the report's directory.
"""

import argparse
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ARENA = "codeclash/arenas/marketclash"
LISTINGS = [
    (
        "Arena",
        [
            f"{ARENA}/marketclash.py",
            f"{ARENA}/MarketClash.Dockerfile",
            "configs/pvp/MarketClash__deepseek-v4-flash__deepseek-v4.1-flash__r15__s50__v2.yaml",
        ],
    ),
    (
        "Engine",
        [
            f"{ARENA}/runtime/market/orderbook.py",
            f"{ARENA}/runtime/market/fundamental.py",
            f"{ARENA}/runtime/market/background.py",
            f"{ARENA}/runtime/market/simulation.py",
            f"{ARENA}/runtime/market/sandbox.py",
            f"{ARENA}/runtime/run_market.py",
            f"{ARENA}/runtime/trader.py",
        ],
    ),
    (
        "Evaluation protocol",
        [
            f"{ARENA}/tools/evaluate.py",
            f"{ARENA}/tools/progress.py",
            f"{ARENA}/tools/rankings.py",
            f"{ARENA}/tools/panel.py",
            f"{ARENA}/tools/outcomes.py",
            f"{ARENA}/tools/attribution.py",
            f"{ARENA}/tools/compare_heldout.py",
        ],
    ),
    (
        "Market generation and validation",
        [
            f"{ARENA}/tools/heldout_markets.py",
            f"{ARENA}/tools/fit_flow_learning.py",
            f"{ARENA}/tools/validate_market.py",
        ],
    ),
]
CORE_COMMITS = {
    "9c137e4": ["codeclash/agents/minisweagent.py", "tests/test_context_overflow.py"],
    "f6309d5": ["codeclash/utils/internet_control.py", "tests/test_internet_control.py"],
}
LANGUAGES = {".py": "python", ".yaml": "yaml", ".Dockerfile": "dockerfile"}


def _fence(text: str, language: str) -> str:
    fence = "````" if "```" in text else "```"
    return f"{fence}{language}\n{text.rstrip()}\n{fence}"


def source_listings() -> str:
    parts = []
    for group, files in LISTINGS:
        parts.append(f"### {group}\n")
        for name in files:
            text = (REPO / name).read_text()
            lines = text.count("\n")
            parts.append(f"#### `{name}` ({lines} lines)\n\n{_fence(text, LANGUAGES.get(Path(name).suffix, ''))}\n")
    return "\n".join(parts)


def core_diffs() -> str:
    parts = []
    for commit, files in CORE_COMMITS.items():
        subject = subprocess.run(
            ["git", "show", "-s", "--format=%h %ad %s", "--date=short", commit],
            cwd=REPO,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
        diff = subprocess.run(
            ["git", "show", "--format=", commit, "--", *files], cwd=REPO, check=True, capture_output=True, text=True
        ).stdout
        parts.append(f"#### {subject}\n\n{_fence(diff, 'diff')}\n")
    return "\n".join(parts)


def expand(markdown: str) -> str:
    return markdown.replace("<!-- SOURCE-LISTINGS -->", source_listings()).replace("<!-- CORE-DIFFS -->", core_diffs())


def reference_docx(workdir: Path) -> Path:
    """Pandoc's default reference document, with smaller body and code text."""
    default = workdir / "default.docx"
    subprocess.run(["pandoc", "-o", str(default), "--print-default-data-file", "reference.docx"], check=True)
    out = workdir / "reference.docx"
    with zipfile.ZipFile(default) as src, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as dst:
        for item in src.infolist():
            data = src.read(item.filename)
            if item.filename == "word/styles.xml":
                styles = data.decode()
                # Body text at 10.5 pt instead of 12, code (the Verbatim Char style) at 8 pt instead of 11.
                head, verbatim, tail = styles.partition('w:styleId="VerbatimChar">')
                tail = tail.replace('<w:sz w:val="22" />', '<w:sz w:val="16" />', 1)
                styles = (head + verbatim + tail).replace(
                    '<w:sz w:val="24" />\n        <w:szCs w:val="24" />',
                    '<w:sz w:val="21" />\n        <w:szCs w:val="21" />',
                )
                data = styles.encode()
            dst.writestr(item, data)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("report", type=Path, help="The report's Markdown, with the marker lines")
    parser.add_argument("--full-md", type=Path, default=None, help="Write the expanded Markdown here")
    parser.add_argument("--docx", type=Path, default=None, help="Write the Word document here")
    args = parser.parse_args(argv)
    full = expand(args.report.read_text())
    if args.full_md:
        args.full_md.write_text(full)
    if args.docx:
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            source = tmp / "report.md"
            source.write_text(full)
            subprocess.run(
                [
                    "pandoc",
                    str(source),
                    "-o",
                    str(args.docx.resolve()),
                    "--toc",
                    "--toc-depth=2",
                    f"--resource-path={args.report.resolve().parent}",
                    f"--reference-doc={reference_docx(tmp)}",
                ],
                check=True,
            )
    return 0


if __name__ == "__main__":
    sys.exit(main())
