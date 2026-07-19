"""Index legislation markdown files into the ChromaDB "mevzuat" collection.

Usage (from the repo root, with the backend virtualenv active):
    python scripts/ingest_mevzuat.py

Add or update statutes by dropping .md files into data/mevzuat/ using the
format described in the README, then simply re-run this script — articles
are upserted by (kanun_no, madde_no), so re-ingesting is idempotent.
"""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.services.mevzuat_parser import parse_mevzuat_file  # noqa: E402
from app.services.vector_store import get_vector_store  # noqa: E402

MEVZUAT_DIR = REPO_ROOT / "data" / "mevzuat"


def main() -> int:
    md_files = sorted(MEVZUAT_DIR.glob("*.md"))
    if not md_files:
        print(f"No .md files found in {MEVZUAT_DIR}")
        return 1

    all_articles = []
    for md_file in md_files:
        articles = parse_mevzuat_file(md_file)
        print(f"  {md_file.name}: {len(articles)} madde ({articles[0].kanun_adi})")
        all_articles.extend(articles)

    print(f"Indexing {len(all_articles)} articles (first run downloads the embedding model)...")
    store = get_vector_store()
    store.add_articles(
        [
            {
                "kanun_adi": a.kanun_adi,
                "kanun_no": a.kanun_no,
                "madde_no": a.madde_no,
                "text": a.text,
            }
            for a in all_articles
        ]
    )
    print(f"Done. 'mevzuat' collection now holds {store.mevzuat_count()} articles.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
