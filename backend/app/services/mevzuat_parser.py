"""Parser for legislation markdown files in data/mevzuat/.

Expected format:
    # KANUN ADI (Kanun No)
    ## Madde 1
    article text...

Blockquote lines (starting with '>') are editorial notes and are skipped.
Each article becomes exactly one RAG chunk — legal articles are the
natural citation unit ([TBK m.112]), so no further splitting is done.
"""

import re
from dataclasses import dataclass
from pathlib import Path

_HEADER_RE = re.compile(r"^#\s+(?P<name>.+?)\s*\((?P<no>[^)]+)\)\s*$")
_MADDE_RE = re.compile(r"^##\s+Madde\s+(?P<madde>\S+)\s*$", re.IGNORECASE)


@dataclass
class Article:
    kanun_adi: str
    kanun_no: str
    madde_no: str
    text: str


class MevzuatFormatError(ValueError):
    pass


def parse_mevzuat_markdown(content: str) -> list[Article]:
    kanun_adi: str | None = None
    kanun_no: str | None = None
    articles: list[Article] = []
    current_madde: str | None = None
    current_lines: list[str] = []

    def flush() -> None:
        nonlocal current_madde, current_lines
        if current_madde is not None:
            text = " ".join(line.strip() for line in current_lines if line.strip())
            if text:
                articles.append(
                    Article(
                        kanun_adi=kanun_adi or "",
                        kanun_no=kanun_no or "",
                        madde_no=current_madde,
                        text=text,
                    )
                )
        current_madde = None
        current_lines = []

    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith(">"):
            continue  # editorial note
        header = _HEADER_RE.match(stripped)
        if header and kanun_adi is None:
            kanun_adi = header.group("name").strip()
            kanun_no = header.group("no").strip()
            continue
        madde = _MADDE_RE.match(stripped)
        if madde:
            flush()
            current_madde = madde.group("madde")
            continue
        if current_madde is not None:
            current_lines.append(stripped)
    flush()

    if kanun_adi is None:
        raise MevzuatFormatError(
            "Missing statute header line: expected '# KANUN ADI (Kanun No)'"
        )
    return articles


def parse_mevzuat_file(path: str | Path) -> list[Article]:
    return parse_mevzuat_markdown(Path(path).read_text(encoding="utf-8"))
