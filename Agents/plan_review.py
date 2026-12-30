"""Decision, human review and change-impact handoff for Council candidates."""
import json
from uuid import uuid4

from Agents.multi_agent_council import MultiAgentCouncil
from Agents.dynamic_replanning_agent import build_dynamic_event_products


class IndependentDecisionAgent:
    def recommend(self, candidates, materials):
        if not materials or not candidates:
            raise ValueError("Missing manifest or candidates")
        council = MultiAgentCouncil()
        rows = [council.evaluate_candidate(c, materials) for c in candidates]
        if len({r["agent_name"] for r in rows}) != len(rows):
            raise ValueError("Duplicate candidate")
        selection = council.select_candidate(rows)
        winner = next(r for r in rows if r["agent_name"] == selection["selected_candidate"])
        return {"selection": selection, "solution": winner["solution"],
                "checks": {r["agent_name"]: r["evaluation"] for r in rows}}


class ChangeImpactAgent:
    def assess(self, plan_id, version, solution, wagon_id):
        wagons = solution["wagons"]
        records = [p for w in wagons for p in w["products"]]
        _, event = build_dynamic_event_products(
            records, solution, "Disable wagon", 1, None, wagon_id)
        affected = event["affected_product_ids"]
        command = dict(plan_id=plan_id, expected_version=version,
                       event_type="Disable wagon", disabled_wagon_id=wagon_id,
                       affected_product_ids=affected, event_id=uuid4().hex)
        return dict(event=event, preserve=[w["wagon_id"] for w in wagons
                                         if w["wagon_id"] != wagon_id],
                    command=command if affected else None)

    def dispatch(self, impact, service):
        if impact["command"]:
            from Agents.replanning_service import ReplanningCommand
            return service.replan(ReplanningCommand(**impact["command"]))


class PlanReviewAgent:
    """Use one SQLite connection per request. Actor comes from the caller."""
    def __init__(self, db):
        self.db = db
        db.executescript("""
        CREATE TABLE IF NOT EXISTS reviews(
          plan TEXT, version INTEGER, status TEXT, evidence TEXT,
          PRIMARY KEY(plan,version));
        CREATE TABLE IF NOT EXISTS review_log(
          id INTEGER PRIMARY KEY, plan TEXT, version INTEGER, actor TEXT,
          action TEXT, note TEXT, recorded TEXT DEFAULT CURRENT_TIMESTAMP);
        """)

    def current(self, plan):
        row = self.db.execute("SELECT version,status,evidence FROM reviews "
                              "WHERE plan=? ORDER BY version DESC LIMIT 1", (plan,)).fetchone()
        return (row[0], row[1], json.loads(row[2])) if row else None

    def submit(self, plan, version, candidates, materials):
        evidence = IndependentDecisionAgent().recommend(candidates, materials)
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            old = self.current(plan)
            if old and version <= old[0]:
                if version == old[0] and old[2] == json.loads(json.dumps(evidence)):
                    return
                raise ValueError("Stale or conflicting version")
            self.db.execute("UPDATE reviews SET status='SUPERSEDED' WHERE plan=? "
                            "AND status IN ('PENDING','APPROVED')", (plan,))
            self.db.execute("INSERT INTO reviews VALUES (?,?,'PENDING',?)",
                            (plan, version, json.dumps(evidence)))
            self.log(plan, version, "Council", "PENDING", evidence["selection"]["selected_candidate"])

    def log(self, plan, version, actor, action, note):
        self.db.execute("INSERT INTO review_log(plan,version,actor,action,note) "
                        "VALUES(?,?,?,?,?)", (plan, version, actor, action, note))

    def act(self, plan, version, actor, action, note=""):
        if not actor.strip():
            raise ValueError("Reviewer required")
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            current = self.current(plan)
            if not current or version != current[0]:
                raise ValueError("Stale version")
            _, status, data = current
            impact = None
            if action == "DISABLE" and status in ("PENDING", "APPROVED"):
                impact = ChangeImpactAgent().assess(plan, version, data["solution"], note)
                action = "SUPERSEDED" if impact["command"] else status
                note = json.dumps(impact)
            elif status != "PENDING" or action not in ("APPROVED", "REJECTED"):
                raise ValueError("Review closed")
            self.db.execute("UPDATE reviews SET status=? WHERE plan=? AND version=?",
                            (action, plan, version))
            self.log(plan, version, actor, action, note)
            return impact
