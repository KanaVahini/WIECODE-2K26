
import json

from fastapi import APIRouter, HTTPException, Query

from ..memory.db import transaction
from ..reply.scenario_scripts import ScenarioScripts


router = APIRouter(
    prefix="/phrases",
    tags=["Phrase Packs"]
)

scripts = ScenarioScripts()


def serialize_phrase(row):

    phrase = dict(row)

    phrase["required_facts"] = json.loads(
        phrase["required_facts"] or "[]"
    )

    phrase["required_context_slots"] = json.loads(
        phrase["required_context_slots"] or "[]"
    )

    phrase["needs_confirm"] = True

    return phrase


@router.get("/")
def list_phrases(
    scenario: str | None = None,
    language: str | None = None,
    slot: str | None = None,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0)
):

    query = """
        SELECT * FROM phrase_packs
        WHERE 1 = 1
    """

    params = []

    if scenario:

        if not scripts.get_script(scenario):
            raise HTTPException(400, "Invalid scenario")

        query += " AND scenario = ?"
        params.append(scenario)

    if language:

        if language not in {"en", "hi", "kn"}:
            raise HTTPException(400, "Unsupported language")

        query += " AND language = ?"
        params.append(language)

    if slot:

        query += " AND slot = ?"
        params.append(slot)

    query += """
        ORDER BY scenario, language, slot, id
        LIMIT ? OFFSET ?
    """

    params.extend([limit, offset])

    with transaction() as conn:

        rows = conn.execute(
            query,
            params
        ).fetchall()

    return [
        serialize_phrase(row)
        for row in rows
    ]


@router.get("/stats")
def phrase_stats():

    with transaction() as conn:

        rows = conn.execute(
            """
            SELECT scenario, language,
                   COUNT(*) AS count
            FROM phrase_packs
            GROUP BY scenario, language
            ORDER BY scenario, language
            """
        ).fetchall()

    groups = [dict(row) for row in rows]

    return {
        "total_phrases": sum(
            group["count"] for group in groups
        ),
        "groups": groups
    }


@router.get("/{phrase_id}")
def get_phrase(phrase_id: str):

    with transaction() as conn:

        row = conn.execute(
            """
            SELECT * FROM phrase_packs
            WHERE id = ?
            """,
            (phrase_id,)
        ).fetchone()

    if not row:
        raise HTTPException(404, "Phrase not found")

    return serialize_phrase(row)
