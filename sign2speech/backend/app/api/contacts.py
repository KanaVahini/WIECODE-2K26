
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..memory.db import transaction
from .profile import require_user


router = APIRouter(prefix="/contacts", tags=["Contacts"])


class ContactCreate(BaseModel):

    name: str = Field(min_length=1, max_length=100)
    relationship: str = ""
    phone: str | None = None
    is_emergency: bool = False


def serialize_contact(row):

    contact = dict(row)
    contact["is_emergency"] = bool(
        contact["is_emergency"]
    )

    return contact


@router.get("/{user_id}")
def list_contacts(user_id: str):

    require_user(user_id)

    with transaction() as conn:

        rows = conn.execute(
            """
            SELECT * FROM contacts
            WHERE user_id = ?
            ORDER BY is_emergency DESC, name
            """,
            (user_id,)
        ).fetchall()

    return [
        serialize_contact(row)
        for row in rows
    ]


@router.post("/{user_id}", status_code=201)
def create_contact(user_id: str, body: ContactCreate):

    require_user(user_id)

    contact_id = f"contact_{uuid4().hex}"

    with transaction() as conn:

        conn.execute(
            """
            INSERT INTO contacts (
                id, user_id, name,
                relationship, phone,
                is_emergency, sensitivity
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                contact_id,
                user_id,
                body.name,
                body.relationship,
                body.phone,
                int(body.is_emergency),
                "L2"
            )
        )

        row = conn.execute(
            """
            SELECT * FROM contacts
            WHERE id = ? AND user_id = ?
            """,
            (contact_id, user_id)
        ).fetchone()

    return serialize_contact(row)


@router.delete("/{user_id}/{contact_id}")
def delete_contact(user_id: str, contact_id: str):

    require_user(user_id)

    with transaction() as conn:

        cursor = conn.execute(
            """
            DELETE FROM contacts
            WHERE user_id = ? AND id = ?
            """,
            (user_id, contact_id)
        )

        if cursor.rowcount != 1:
            raise HTTPException(404, "Contact not found")

    return {"deleted": True}
