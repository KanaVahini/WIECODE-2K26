
import json

from ..memory.db import transaction


class ScenarioScripts:

    def get_script(self, scenario):

        with transaction() as conn:

            row = conn.execute(
                """
                SELECT script
                FROM scenario_scripts
                WHERE scenario = ?
                """,
                (scenario,)
            ).fetchone()

        if row is None:
            return {}

        return json.loads(row["script"])

    def list_scenarios(self):

        with transaction() as conn:

            rows = conn.execute(
                """
                SELECT scenario
                FROM scenario_scripts
                ORDER BY scenario
                """
            ).fetchall()

        return [row["scenario"] for row in rows]

    def get_partner_role(self, scenario):

        script = self.get_script(scenario)

        return script.get("partner_role")

    def get_slots(self, scenario):

        script = self.get_script(scenario)

        return script.get("open_slots", [])

    def get_open_slots(self, scenario, filled_slots=None):

        filled_slots = filled_slots or {}

        return [
            slot
            for slot in self.get_slots(scenario)
            if slot not in filled_slots
            or filled_slots[slot] is None
            or filled_slots[slot] == ""
        ]

    def next_expected_slot(
        self,
        scenario,
        filled_slots=None
    ):

        slots = self.get_open_slots(
            scenario,
            filled_slots
        )

        return slots[0] if slots else None

    def is_valid_slot(self, scenario, slot):

        return slot in self.get_slots(scenario)


if __name__ == "__main__":

    scripts = ScenarioScripts()

    print("Available scenarios:")
    print(scripts.list_scenarios())

    print("\nHospital slots:")
    print(scripts.get_slots("hospital_opd"))

    print("\nPartner role:")
    print(scripts.get_partner_role("hospital_opd"))

    print("\nNext expected slot:")
    print(
        scripts.next_expected_slot(
            "hospital_opd",
            {"complaint": "fever"}
        )
    )

    assert len(scripts.list_scenarios()) == 6

    assert (
        scripts.get_partner_role("hospital_opd")
        == "doctor"
    )

    assert scripts.is_valid_slot(
        "hospital_opd",
        "allergy"
    )

    print("\nScenario script smoke tests passed.")
