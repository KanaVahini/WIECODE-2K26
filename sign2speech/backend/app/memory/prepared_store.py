
import json

from uuid import uuid4

from .db import transaction
from .profile_store import utc_now
from .context_store import ContextStore
from ..policy.policy_gate import PolicyGate


class PreparedMessageStore:

    def __init__(self):

        self.contexts = ContextStore()
        self.policy = PolicyGate()

    def add_message(
        self,
        user_id,
        context_id,
        text,
        language="en"
    ):

        text = text.strip()

        if not text:
            raise ValueError("Message cannot be empty")

        if len(text) > 1000:
            raise ValueError("Message is too long")

        if language not in {"en", "hi", "kn", "kn-en"}:
            raise ValueError("Unsupported language")

        if self.policy.contains_secret(text):
            raise ValueError("Confidential information detected")

        context = self.contexts.get_context(
            user_id,
            context_id
        )

        if not context:
            raise ValueError("Context not found")

        if context["status"] not in {
            "upcoming", "active"
        }:
            raise ValueError("Context is closed")

        message = {
            "id": f"msg_{uuid4().hex}",
            "text": text,
            "language": language,
            "confirmed": False,
            "one_button": False,
            "created_at": utc_now()
        }

        messages = context["prepared_messages"]

        messages.append(message)

        self._save_messages(
            user_id,
            context_id,
            messages
        )

        return message

    def _save_messages(
        self,
        user_id,
        context_id,
        messages
    ):

        with transaction() as conn:

            cursor = conn.execute(
                """
                UPDATE contexts
                SET prepared_messages = ?,
                    updated_at = ?
                WHERE user_id = ?
                  AND id = ?
                  AND status IN ('upcoming', 'active')
                """,
                (
                    json.dumps(
                        messages,
                        ensure_ascii=False
                    ),
                    utc_now(),
                    user_id,
                    context_id
                )
            )

            if cursor.rowcount != 1:
                raise ValueError("Context unavailable")

    def list_messages(
        self,
        user_id,
        context_id
    ):

        context = self.contexts.get_context(
            user_id,
            context_id
        )

        if not context:
            raise ValueError("Context not found")

        return context["prepared_messages"]

    def confirm_message(
        self,
        user_id,
        context_id,
        message_id
    ):

        messages = self.list_messages(
            user_id,
            context_id
        )

        for message in messages:

            if message.get("id") == message_id:

                if self.policy.contains_secret(
                    message["text"]
                ):
                    raise ValueError("Restricted message")

                message["confirmed"] = True
                message["one_button"] = True
                message["confirmed_at"] = utc_now()

                self._save_messages(
                    user_id,
                    context_id,
                    messages
                )

                return message

        raise ValueError("Message not found")

    def get_ready_messages(
        self,
        user_id,
        context_id
    ):

        context = self.contexts.get_context(
            user_id,
            context_id
        )

        if not context:
            raise ValueError("Context not found")

        if context["status"] != "active":
            return []

        return [
            message
            for message in context["prepared_messages"]
            if message.get("confirmed")
            and message.get("one_button")
            and not self.policy.contains_secret(
                message["text"]
            )
        ]

    def get_for_speech(
        self,
        user_id,
        context_id,
        message_id,
        user_confirmed=False
    ):

        if user_confirmed is not True:
            raise ValueError("User confirmation required")

        messages = self.get_ready_messages(
            user_id,
            context_id
        )

        for message in messages:

            if message.get("id") == message_id:

                return {
                    "text": message["text"],
                    "language": message["language"],
                    "source": "prepared_message",
                    "user_confirmed": True
                }

        raise ValueError("Message unavailable")

    def delete_message(
        self,
        user_id,
        context_id,
        message_id
    ):

        messages = self.list_messages(
            user_id,
            context_id
        )

        remaining = [
            message
            for message in messages
            if message.get("id") != message_id
        ]

        if len(remaining) == len(messages):
            return False

        self._save_messages(
            user_id,
            context_id,
            remaining
        )

        return True
