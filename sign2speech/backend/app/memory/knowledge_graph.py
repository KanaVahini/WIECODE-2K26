import json
from collections import deque

from .db import transaction, init_db, BACKEND_DIR
from .profile_store import (
    ProfileStore,
    is_fact_valid,
    deserialize_fact
)


SENSITIVITY_RANK = {
    "L0": 0,
    "L1": 1,
    "L2": 2,
    "L3": 3
}


def migrate_graph_schema():
    """Add graph evidence support to the existing database."""

    with transaction() as conn:

        columns = {
            row["name"]
            for row in conn.execute(
                "PRAGMA table_info(kg_edges)"
            ).fetchall()
        }

        if "evidence_ids" not in columns:

            conn.execute("""
                ALTER TABLE kg_edges
                ADD COLUMN evidence_ids TEXT DEFAULT '[]'
            """)


def allowed_in_context(item, scenario, partner_role=None):
    """Preliminary privacy and temporal filtering."""

    sensitivity = item.get("sensitivity", "L0")

    if sensitivity not in {"L0", "L1", "L2"}:
        return False

    if not is_fact_valid(item):
        return False

    scenarios = item.get("allowed_scenarios") or []
    roles = item.get("allowed_roles") or []

    if scenarios and scenario not in scenarios:
        return False

    if roles and partner_role not in roles:
        return False

    if sensitivity == "L2":

        if not scenario or scenario not in scenarios:
            return False

    return True


def deserialize_node(row):

    if row is None:
        return None

    node = dict(row)

    node["properties"] = json.loads(
        node["properties"] or "{}"
    )

    return node


def deserialize_edge(row):

    edge = dict(row)

    for field in (
        "allowed_scenarios",
        "allowed_roles",
        "evidence_ids"
    ):
        edge[field] = json.loads(edge[field] or "[]")

    return edge


class KnowledgeGraph:

    def __init__(self):

        init_db()
        migrate_graph_schema()

    def load_seed_graph(self, user_id, file_path=None):
        """Import the synthetic knowledge graph."""

        if file_path is None:

            file_path = (
                BACKEND_DIR
                / "data"
                / "seed"
                / "knowledge_graph.json"
            )

        with open(file_path, "r", encoding="utf-8") as file:
            data = json.load(file)

        nodes_inserted = 0
        edges_inserted = 0

        with transaction() as conn:

            user = conn.execute("""
                SELECT synthetic FROM users
                WHERE id = ?
            """, (user_id,)).fetchone()

            if user is None:
                raise ValueError("User does not exist")

            if not user["synthetic"]:
                raise ValueError(
                    "Seed graph requires a synthetic user"
                )

            node_ids = {
                node["id"] for node in data["nodes"]
            }

            if user_id not in node_ids:
                raise ValueError("Graph root does not match user")

            for node in data["nodes"]:

                properties = {
                    key: value
                    for key, value in node.items()
                    if key not in {"id", "type", "label"}
                }

                existing = conn.execute("""
                    SELECT user_id FROM kg_nodes
                    WHERE id = ?
                """, (node["id"],)).fetchone()

                if existing:

                    if existing["user_id"] != user_id:
                        raise ValueError("Node ownership conflict")

                    continue

                conn.execute("""
                    INSERT INTO kg_nodes (
                        id,
                        user_id,
                        node_type,
                        label,
                        properties
                    )
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    node["id"],
                    user_id,
                    node["type"],
                    node["label"],
                    json.dumps(
                        properties,
                        ensure_ascii=False
                    )
                ))

                nodes_inserted += 1

            for edge in data["edges"]:

                if (
                    edge["subject"] not in node_ids
                    or edge["object"] not in node_ids
                ):
                    raise ValueError("Invalid graph relationship")

                evidence_ids = edge.get("evidence_ids", [])

                if not evidence_ids:
                    raise ValueError("Missing graph evidence")

                for fact_id in evidence_ids:

                    fact = conn.execute("""
                        SELECT id FROM facts
                        WHERE id = ? AND user_id = ?
                    """, (fact_id, user_id)).fetchone()

                    if fact is None:
                        raise ValueError(
                            f"Missing evidence: {fact_id}"
                        )

                existing = conn.execute("""
                    SELECT user_id FROM kg_edges
                    WHERE id = ?
                """, (edge["id"],)).fetchone()

                if existing:

                    if existing["user_id"] != user_id:
                        raise ValueError("Edge ownership conflict")

                    continue

                conn.execute("""
                    INSERT INTO kg_edges (
                        id,
                        user_id,
                        subject_id,
                        relation,
                        object_id,
                        sensitivity,
                        allowed_scenarios,
                        allowed_roles,
                        consent_scope,
                        source,
                        confidence,
                        valid_from,
                        valid_to,
                        evidence_ids
                    )
                    VALUES (
                        ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, ?, ?, ?
                    )
                """, (
                    edge["id"],
                    user_id,
                    edge["subject"],
                    edge["relation"],
                    edge["object"],
                    edge.get("sensitivity", "L1"),
                    json.dumps(
                        edge.get("allowed_scenarios", [])
                    ),
                    json.dumps(
                        edge.get("allowed_roles", [])
                    ),
                    edge.get("consent_scope"),
                    edge.get("source", "synthetic"),
                    edge.get("confidence", 1.0),
                    edge.get("valid_from"),
                    edge.get("valid_to"),
                    json.dumps(evidence_ids)
                ))

                edges_inserted += 1

        return {
            "nodes_inserted": nodes_inserted,
            "edges_inserted": edges_inserted,
            **self.stats(user_id)
        }

    def get_node(self, user_id, node_id):
        """Retrieve a node belonging to the current user."""

        with transaction() as conn:

            row = conn.execute("""
                SELECT * FROM kg_nodes
                WHERE id = ? AND user_id = ?
            """, (node_id, user_id)).fetchone()

        return deserialize_node(row)

    def _eligible_evidence(
        self,
        conn,
        user_id,
        edge,
        scenario,
        partner_role
    ):
        """Revalidate graph evidence against current facts."""

        facts = []

        if not edge["evidence_ids"]:
            return None

        for fact_id in edge["evidence_ids"]:

            row = conn.execute("""
                SELECT * FROM facts
                WHERE id = ? AND user_id = ?
            """, (fact_id, user_id)).fetchone()

            if row is None:
                return None

            fact = deserialize_fact(row)

            if not fact["confirmed"]:
                return None

            if not allowed_in_context(
                fact, scenario, partner_role
            ):
                return None

            facts.append(fact)

        return facts

    def _node_is_current(self, node, facts):
        """
        Prevent stale graph labels from overriding
        updated profile facts.
        """

        if node["node_type"] == "User":
            return True

        return any(
            fact["slot"] == node["node_type"]
            and str(fact["value"]) == node["label"]
            for fact in facts
        )

    def get_neighbors(
        self,
        user_id,
        node_id,
        scenario,
        partner_role=None,
        relation=None
    ):
        """Retrieve eligible outgoing graph relationships."""

        results = []

        with transaction() as conn:

            query = """
                SELECT * FROM kg_edges
                WHERE user_id = ?
                  AND subject_id = ?
            """

            params = [user_id, node_id]

            if relation is not None:
                query += " AND relation = ?"
                params.append(relation)

            rows = conn.execute(query, params).fetchall()

            for row in rows:

                edge = deserialize_edge(row)

                if not allowed_in_context(
                    edge, scenario, partner_role
                ):
                    continue

                facts = self._eligible_evidence(
                    conn,
                    user_id,
                    edge,
                    scenario,
                    partner_role
                )

                if facts is None:
                    continue

                subject = conn.execute("""
                    SELECT * FROM kg_nodes
                    WHERE id = ? AND user_id = ?
                """, (
                    edge["subject_id"],
                    user_id
                )).fetchone()

                target = conn.execute("""
                    SELECT * FROM kg_nodes
                    WHERE id = ? AND user_id = ?
                """, (
                    edge["object_id"],
                    user_id
                )).fetchone()

                subject = deserialize_node(subject)
                target = deserialize_node(target)

                if subject is None or target is None:
                    continue

                if not allowed_in_context(
                    subject["properties"],
                    scenario,
                    partner_role
                ):
                    continue

                if not allowed_in_context(
                    target["properties"],
                    scenario,
                    partner_role
                ):
                    continue

                if not self._node_is_current(subject, facts):
                    continue

                if not self._node_is_current(target, facts):
                    continue

                levels = [
                    edge["sensitivity"],
                    subject["properties"].get(
                        "sensitivity", "L0"
                    ),
                    target["properties"].get(
                        "sensitivity", "L0"
                    )
                ]

                levels.extend(
                    fact["sensitivity"] for fact in facts
                )

                sensitivity = max(
                    levels,
                    key=lambda level: SENSITIVITY_RANK[level]
                )

                results.append({
                    "edge_id": edge["id"],
                    "subject_id": edge["subject_id"],
                    "relation": edge["relation"],
                    "object_id": edge["object_id"],
                    "node_type": target["node_type"],
                    "value": target["label"],
                    "evidence_ids": edge["evidence_ids"],
                    "sensitivity": sensitivity,
                    "confidence": min(
                        [edge["confidence"]]
                        + [f["confidence"] for f in facts]
                    ),
                    "needs_confirm": True,
                    "source": "knowledge_graph"
                })

        return results

    def traverse(
        self,
        user_id,
        scenario,
        partner_role=None,
        start_node_id=None,
        max_hops=2,
        target_type=None,
        relation_path=None
    ):
        """Breadth-first graph traversal with provenance."""

        if max_hops not in {1, 2}:
            raise ValueError("Only 1 or 2 hops are supported")

        if relation_path is not None:

            if not 1 <= len(relation_path) <= max_hops:
                raise ValueError("Invalid relation path")

        start_node_id = start_node_id or user_id

        if self.get_node(user_id, start_node_id) is None:
            return []

        queue = deque([
            (start_node_id, [], {start_node_id})
        ])

        results = []

        while queue:

            current_id, path, visited = queue.popleft()

            if len(path) >= max_hops:
                continue

            if (
                relation_path is not None
                and len(path) >= len(relation_path)
            ):
                continue

            required_relation = (
                relation_path[len(path)]
                if relation_path is not None
                else None
            )

            neighbors = self.get_neighbors(
                user_id=user_id,
                node_id=current_id,
                scenario=scenario,
                partner_role=partner_role,
                relation=required_relation
            )

            for neighbor in neighbors:

                next_id = neighbor["object_id"]

                if next_id in visited:
                    continue

                new_path = path + [neighbor]

                evidence_ids = list(dict.fromkeys(
                    fact_id
                    for step in new_path
                    for fact_id in step["evidence_ids"]
                ))

                sensitivity = max(
                    (
                        step["sensitivity"]
                        for step in new_path
                    ),
                    key=lambda level: SENSITIVITY_RANK[level]
                )

                result = {
                    "node_id": next_id,
                    "slot": neighbor["node_type"],
                    "value": neighbor["value"],
                    "hops": len(new_path),
                    "path": new_path,
                    "evidence_ids": evidence_ids,
                    "sensitivity": sensitivity,
                    "confidence": min(
                        step["confidence"]
                        for step in new_path
                    ),
                    "needs_confirm": True,
                    "source": "knowledge_graph"
                }

                type_matches = (
                    target_type is None
                    or result["slot"] == target_type
                )

                path_matches = (
                    relation_path is None
                    or len(new_path) == len(relation_path)
                )

                if type_matches and path_matches:
                    results.append(result)

                queue.append((
                    next_id,
                    new_path,
                    visited | {next_id}
                ))

        results.sort(
            key=lambda item: (
                -item["confidence"],
                item["hops"]
            )
        )

        return results

    def get_related_facts(
        self,
        user_id,
        slot,
        scenario,
        partner_role=None,
        max_hops=2
    ):
        """Retrieve graph evidence for a requested slot."""

        return self.traverse(
            user_id=user_id,
            scenario=scenario,
            partner_role=partner_role,
            max_hops=max_hops,
            target_type=slot
        )

    def stats(self, user_id):
        """Return graph size for the specified user."""

        with transaction() as conn:

            nodes = conn.execute("""
                SELECT COUNT(*) FROM kg_nodes
                WHERE user_id = ?
            """, (user_id,)).fetchone()[0]

            edges = conn.execute("""
                SELECT COUNT(*) FROM kg_edges
                WHERE user_id = ?
            """, (user_id,)).fetchone()[0]

        return {
            "total_nodes": nodes,
            "total_edges": edges
        }


if __name__ == "__main__":

    init_db()

    profile = ProfileStore()
    profile_result = profile.load_demo_profile()

    user_id = profile_result["user_id"]

    graph = KnowledgeGraph()

    print("\nLoading synthetic knowledge graph...")

    result = graph.load_seed_graph(user_id)

    print(json.dumps(result, indent=2))

    # TEST 1: Direct relationship
    print("\n--- TEST 1: One-hop allergy retrieval ---")

    allergies = graph.get_related_facts(
        user_id=user_id,
        slot="allergy",
        scenario="hospital_opd",
        partner_role="doctor",
        max_hops=1
    )

    assert len(allergies) == 1
    assert allergies[0]["value"] == "Penicillin"

    print("Retrieved:", allergies[0]["value"])
    print("Hops:", allergies[0]["hops"])
    print("Evidence:", allergies[0]["evidence_ids"])
    print("PASS")

    # TEST 2: Multi-hop reasoning
    print("\n--- TEST 2: Two-hop medical reasoning ---")

    treatments = graph.traverse(
        user_id=user_id,
        scenario="hospital_opd",
        partner_role="doctor",
        max_hops=2,
        target_type="medication",
        relation_path=[
            "HAS_CONDITION",
            "TREATED_WITH"
        ]
    )

    assert len(treatments) == 1

    treatment = treatments[0]

    assert treatment["value"] == "Metformin 500 mg"
    assert treatment["hops"] == 2

    assert set(treatment["evidence_ids"]) == {
        "f_condition",
        "f_medication"
    }

    for step in treatment["path"]:
        print(
            step["relation"],
            "->",
            step["value"]
        )

    print("Retrieved:", treatment["value"])
    print("Hops:", treatment["hops"])
    print("Evidence:", treatment["evidence_ids"])
    print("Confirmation:", treatment["needs_confirm"])
    print("PASS")

    # TEST 3: Privacy filtering
    print("\n--- TEST 3: Medical facts at a shop ---")

    blocked = graph.get_related_facts(
        user_id=user_id,
        slot="medication",
        scenario="shop",
        partner_role="shopkeeper"
    )

    assert blocked == []

    print("Retrieved:", blocked)
    print("PASS")

    # TEST 4: Cross-user isolation
    print("\n--- TEST 4: Cross-user isolation ---")

    unauthorized = graph.traverse(
        user_id="another_user",
        start_node_id=user_id,
        scenario="hospital_opd",
        partner_role="doctor"
    )

    assert unauthorized == []

    print("Retrieved:", unauthorized)
    print("PASS")

    # TEST 5: Financial information
    print("\n--- TEST 5: Bank account retrieval ---")

    account = graph.get_related_facts(
        user_id=user_id,
        slot="account_last4",
        scenario="bank",
        partner_role="bank_staff"
    )

    assert len(account) == 1
    assert account[0]["value"] == "4821"
    assert account[0]["needs_confirm"] is True

    print("Retrieved:", account[0]["value"])
    print("Sensitivity:", account[0]["sensitivity"])
    print("PASS")

    # TEST 6: Missing information
    print("\n--- TEST 6: Unknown fact ---")

    missing = graph.get_related_facts(
        user_id=user_id,
        slot="father_name",
        scenario="hospital_opd"
    )

    assert missing == []

    print("Retrieved:", missing)
    print("PASS")

    print("\nAll knowledge graph smoke tests passed!")