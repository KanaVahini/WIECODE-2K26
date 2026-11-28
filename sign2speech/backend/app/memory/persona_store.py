import json

from .db import transaction, init_db, BACKEND_DIR
from .profile_store import utc_now


class PersonaStore:

    def get_persona(self, user_id):

        with transaction() as conn:
            row = conn.execute("""
                SELECT * FROM personas
                WHERE user_id = ?
            """, (user_id,)).fetchone()

        if row is None:
            return None

        persona = dict(row)

        persona["style_samples"] = json.loads(
            persona["style_samples"]
        )

        persona["style_stats"] = json.loads(
            persona["style_stats"]
        )

        return persona

    def load_seed_persona(self, file_path=None):

        file_path = file_path or (
            BACKEND_DIR / "data" / "seed" / "persona.json"
        )

        with open(file_path, encoding="utf-8") as file:
            data = json.load(file)

        user_id = data["user_id"]

        stats = {
            "preferred_languages": data["preferred_languages"],
            "times_accepted": 0,
            "times_edited": 0,
            "total_words": 0,
            "average_words": 0,
            "language_counts": {},
            "source": "synthetic"
        }

        with transaction() as conn:

            user = conn.execute("""
                SELECT synthetic FROM users WHERE id = ?
            """, (user_id,)).fetchone()

            if not user or not user["synthetic"]:
                raise ValueError("Expected synthetic user")

            conn.execute("""
                INSERT INTO personas (
                    user_id,
                    preferred_language,
                    speaking_style,
                    style_samples,
                    style_stats,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(user_id) DO NOTHING
            """, (
                user_id,
                data["preferred_languages"][0],
                data["style"],
                json.dumps(
                    data["style_exemplars"],
                    ensure_ascii=False
                ),
                json.dumps(stats),
                utc_now()
            ))

        return self.get_persona(user_id)

    def update_preferences(
        self,
        user_id,
        language=None,
        speaking_style=None
    ):

        with transaction() as conn:

            conn.execute("""
                INSERT INTO personas (user_id)
                VALUES (?)
                ON CONFLICT(user_id) DO NOTHING
            """, (user_id,))

            conn.execute("""
                UPDATE personas
                SET preferred_language =
                        COALESCE(?, preferred_language),
                    speaking_style =
                        COALESCE(?, speaking_style),
                    updated_at = ?
                WHERE user_id = ?
            """, (
                language,
                speaking_style,
                utc_now(),
                user_id
            ))

        return self.get_persona(user_id)

    def add_style_sample(
        self,
        user_id,
        text,
        language,
        sensitivity="L0"
    ):

        # Sensitive personal replies must not become
        # reusable style exemplars.
        if sensitivity != "L0":
            return False

        if not text.strip():
            return False

        with transaction() as conn:

            row = conn.execute("""
                SELECT style_samples FROM personas
                WHERE user_id = ?
            """, (user_id,)).fetchone()

            if row is None:
                raise ValueError("Persona not found")

            samples = json.loads(row["style_samples"])

            sample = {
                "text": text.strip(),
                "language": language
            }

            if sample not in samples:
                samples.append(sample)

            samples = samples[-30:]

            conn.execute("""
                UPDATE personas
                SET style_samples = ?, updated_at = ?
                WHERE user_id = ?
            """, (
                json.dumps(samples, ensure_ascii=False),
                utc_now(),
                user_id
            ))

        return True

    def record_feedback(
        self,
        user_id,
        action,
        final_text,
        language
    ):

        if action not in {"accept", "edit"}:
            return self.get_persona(user_id)

        if not final_text.strip():
            raise ValueError("Final reply cannot be empty")

        with transaction() as conn:

            row = conn.execute("""
                SELECT style_stats FROM personas
                WHERE user_id = ?
            """, (user_id,)).fetchone()

            if row is None:
                raise ValueError("Persona not found")

            stats = json.loads(row["style_stats"])

            key = (
                "times_accepted"
                if action == "accept"
                else "times_edited"
            )

            stats[key] = stats.get(key, 0) + 1

            stats["total_words"] = (
                stats.get("total_words", 0)
                + len(final_text.split())
            )

            total = (
                stats.get("times_accepted", 0)
                + stats.get("times_edited", 0)
            )

            stats["average_words"] = round(
                stats["total_words"] / total, 2
            )

            counts = stats.setdefault(
                "language_counts", {}
            )

            counts[language] = counts.get(language, 0) + 1

            conn.execute("""
                UPDATE personas
                SET style_stats = ?, updated_at = ?
                WHERE user_id = ?
            """, (
                json.dumps(stats),
                utc_now(),
                user_id
            ))

        return self.get_persona(user_id)

    def get_style_guidance(self, user_id):

        persona = self.get_persona(user_id)

        if not persona:
            return {
                "language": "en",
                "style": "short and polite",
                "target_words": 12,
                "examples": []
            }

        average = persona["style_stats"].get(
            "average_words", 0
        )

        return {
            "language": persona["preferred_language"],
            "style": persona["speaking_style"],
            "target_words": max(
                3, min(30, round(average or 12))
            ),
            "examples": persona["style_samples"]
        }


if __name__ == "__main__":

    init_db()

    store = PersonaStore()

    persona = store.load_seed_persona()

    assert persona["user_id"] == "usr_demo_001"
    assert persona["speaking_style"] == "short and polite"

    guidance = store.get_style_guidance(
        "usr_demo_001"
    )

    print("\nPersona loaded successfully!")

    print(json.dumps(
        guidance,
        indent=2,
        ensure_ascii=False
    ))

    assert store.get_persona("unknown_user") is None

    print("\nAll persona smoke tests passed!")