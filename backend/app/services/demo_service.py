"""DEMO_MODE support: seed a prebuilt demo case so the whole flow can be
shown without an API key. Fully implemented in the demo/packaging phase;
the seeder is a safe no-op until the fixture files exist."""

import json
import logging
from pathlib import Path

from ..config import get_settings

logger = logging.getLogger(__name__)


def load_demo_fixture(name: str) -> dict | list | None:
    """Load a JSON fixture from examples/demo_package/, or None if missing."""
    path = Path(get_settings().demo_package_dir) / f"{name}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


async def seed_demo_case() -> None:
    """Insert the demo case (documents, passages, summary) if not present."""
    fixture = load_demo_fixture("demo_case")
    if fixture is None:
        logger.warning(
            "DEMO_MODE is on but examples/demo_package/demo_case.json is missing; "
            "demo case was not seeded."
        )
        return

    from sqlalchemy import select

    from ..database import SessionLocal
    from ..models import Case, CaseSummary, Document, Passage

    async with SessionLocal() as db:
        existing = await db.execute(select(Case).where(Case.title == fixture["title"]))
        if existing.scalar_one_or_none() is not None:
            return

        case = Case(
            title=fixture["title"],
            case_type=fixture.get("case_type"),
            represented_party=fixture.get("represented_party", "davaci"),
            status="summary_review",
        )
        db.add(case)
        await db.flush()

        # Fixture passage keys (e.g. "p1") -> real DB passage ids
        passage_id_map: dict[str, int] = {}
        for doc_fixture in fixture["documents"]:
            document = Document(
                case_id=case.id,
                file_name=doc_fixture["file_name"],
                document_type=doc_fixture["document_type"],
                page_count=doc_fixture["page_count"],
            )
            db.add(document)
            await db.flush()
            for index, passage_fixture in enumerate(doc_fixture["passages"]):
                passage = Passage(
                    document_id=document.id,
                    page_number=passage_fixture["page_number"],
                    passage_index=index,
                    text=passage_fixture["text"],
                )
                db.add(passage)
                await db.flush()
                passage_id_map[passage_fixture["key"]] = passage.id

        summary_json = resolve_passage_keys(fixture["summary"], passage_id_map)
        db.add(CaseSummary(case_id=case.id, summary_json=summary_json, approved=False))
        await db.commit()
        logger.info("Demo case '%s' seeded with id=%d", case.title, case.id)


async def build_passage_key_map(db, case_id: int) -> dict[str, int]:
    """Rebuild the fixture-key -> DB-id mapping for the seeded demo case.

    Keys are deterministic: fixtures label passages "p1", "p2", ... in
    document order, which matches the insertion order used by
    seed_demo_case (documents ordered as in the fixture, passages by
    passage_index).
    """
    from sqlalchemy import select

    from ..models import Document, Passage

    result = await db.execute(
        select(Passage.id)
        .join(Document, Passage.document_id == Document.id)
        .where(Document.case_id == case_id)
        .order_by(Document.id, Passage.passage_index)
    )
    return {f"p{index + 1}": row[0] for index, row in enumerate(result.all())}


async def load_demo_package(db, case) -> dict | None:
    """Load the prebuilt prep package with passage keys resolved to DB ids."""
    fixture = load_demo_fixture("prep_package")
    if fixture is None:
        return None
    key_map = await build_passage_key_map(db, case.id)
    return resolve_passage_keys(fixture, key_map)


async def load_demo_rehearsal_script(db, case) -> dict | None:
    """Load the scripted demo rehearsal exchange with resolved passage keys."""
    fixture = load_demo_fixture("rehearsal_script")
    if fixture is None:
        return None
    key_map = await build_passage_key_map(db, case.id)
    return resolve_passage_keys(fixture, key_map)


def resolve_passage_keys(node, passage_id_map: dict[str, int]):
    """Recursively replace fixture passage keys ("p1") with real DB ids in
    any *_passage_id / *_passage_ids field."""
    if isinstance(node, dict):
        resolved = {}
        for key, value in node.items():
            if key.endswith("_passage_id"):
                resolved[key] = passage_id_map.get(value) if isinstance(value, str) else value
            elif key.endswith("_passage_ids") and isinstance(value, list):
                resolved[key] = [
                    passage_id_map.get(v) if isinstance(v, str) else v
                    for v in value
                    if not isinstance(v, str) or v in passage_id_map
                ]
            else:
                resolved[key] = resolve_passage_keys(value, passage_id_map)
        return resolved
    if isinstance(node, list):
        return [resolve_passage_keys(item, passage_id_map) for item in node]
    return node
