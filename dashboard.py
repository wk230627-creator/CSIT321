"""Loopback-only review API for synthetic steel batches."""
import json
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from uuid import uuid4

from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse, FileResponse
from starlette.routing import Route, Mount
from starlette.staticfiles import StaticFiles

from Agents.plan_review import ChangeImpactAgent
from Agents.planning_service import PlanningService, PlanCommand, build_strategy_plan
from Agents.replanning_service import ReplanningService
from Agents.state_repository import SQLiteStateRepository
from Agents.integrity_service import verify_plan_artifacts
from Agents.validation_agent import ValidationAgent

BASE = Path(__file__).resolve().parent


class Desk:
    def __init__(self, root):
        root.mkdir(parents=True, exist_ok=True)
        self.root = root
        self.repo = SQLiteStateRepository(root / "desk.db")
        self.planner = PlanningService(self.repo)
        self.replanner = ReplanningService(self.repo, self.planner)
        self.file = root / "review.json"
        self.lock = Lock()
        self.state = json.loads(self.file.read_text()) if self.file.exists() else {"history": []}

    def record(self, action, actor, note):
        self.state["history"].insert(0, dict(time=datetime.now(timezone.utc).isoformat(),
            action=action, actor=actor, note=note, plan=self.state["id"]))
        tmp = self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state), encoding="utf8")
        tmp.replace(self.file)

    def create(self, count):
        if type(count) is not int or not 8 <= count <= 32:
            raise ValueError("Choose 8 to 32 coils.")
        folder = self.root / uuid4().hex[:10]
        folder.mkdir()
        path = folder / "products.json"
        products = [dict(material_no=f"SC-{i+101}", destination="Sydney", thickness=1.0,
                         width=1200., outer_diameter=1500., gross_weight_tonne=13+i%4*.5,
                         net_weight_tonne=12.8+i%4*.5) for i in range(count)]
        path.write_text(json.dumps(products))
        result = self.planner.create_plan(PlanCommand(products_path=path, run_dir=folder,
            strategy_plan=build_strategy_plan("Agent decides", 2.0),
            data_intake_audit={"source":"synthetic"}, time_budget_seconds=2.,
            generate_visuals=False))
        self.state.update(id=result["plan"]["plan_id"], disabled=[], impact=None, blocked=False)
        self.record("Batch planned", "Council", f"{count} coils")

    def view(self):
        plan = self.repo.get_plan(self.state["id"])
        verify_plan_artifacts(plan)
        solution = json.loads(Path(plan["payload"]["solution_path"]).read_text(encoding="utf8"))
        products = json.loads((Path(plan["run_dir"])/"products.json").read_text(encoding="utf8"))
        check = ValidationAgent().validate(solution, [p["material_no"] for p in products],
                                           self.state["disabled"])
        council = solution["multi_agent_council"]
        return dict(**self.state, status="blocked" if self.state["blocked"] else plan["status"],
                    version=plan["version"], wagons=solution["wagons"], valid=check["is_valid"],
                    candidates=council["evaluation_matrix"], decision=council["coordinator_decision"])

    def handle(self, data=None):
        with self.lock:
            if "id" not in self.state:
                self.create(20)
            view = self.view()
            if data is None:
                return view
            pid, v = view["id"], view["version"]
            if (data.get("id"), data.get("version"), data.get("status")) != (pid, v, view["status"]):
                raise ValueError("Plan changed. Refresh before continuing.")
            op = data.get("action")
            if op == "new":
                self.create(data.get("count"))
                return self.view()
            actor, note = data.get("actor",""), data.get("note","")
            if not isinstance(actor,str) or not actor.strip() or len(actor)>60 or not isinstance(note,str) or len(note)>400:
                raise ValueError("Enter a reviewer and a short note.")
            if op in ("approve","return") and view["status"] == "pending_approval":
                if op == "approve":
                    if not view["valid"]:
                        raise ValueError("Independent validation failed.")
                    self.planner.approve_plan(pid,v,approved_by=actor)
                    self.record("Approved",actor,note)
                else:
                    if not note.strip():
                        raise ValueError("A return reason is required.")
                    self.planner.reject_plan(pid,v,rejected_by=actor,reason=note)
                    self.record("Returned",actor,note)
            elif op in ("preview","disable") and view["status"] == "active":
                impact = ChangeImpactAgent().assess(pid,v,view,data.get("wagon"))
                if op == "preview":
                    return impact
                if not impact["command"]:
                    raise ValueError("No affected cargo.")
                self.state["impact"] = impact
                impact["before"] = {w["wagon_id"]: sorted(p["material_no"] for p in w["products"])
                                    for w in view["wagons"]}
                self.state["disabled"].append(data["wagon"])
                self.state["blocked"] = True
                self.record("Wagon unavailable",actor,data["wagon"])
                self.recover()
            elif op == "retry" and view["status"] == "blocked":
                self.recover()
            else:
                raise ValueError("Action unavailable for this version.")
            return self.view()

    def recover(self):
        result = ChangeImpactAgent().dispatch(self.state["impact"], self.replanner)
        self.state.update(id=result["plan"]["plan_id"], blocked=False)
        self.record("Replanned", "Council", "Independent review required")


def create_app(root):
    desk = Desk(root)

    async def api(request):
        try:
            data = None
            if request.method == "POST":
                if request.headers.get("x-review") != "local" or request.headers.get("origin",str(request.base_url).rstrip("/")) != str(request.base_url).rstrip("/"):
                    return JSONResponse({"error":"Local requests only."},403)
                data = await request.json()
                if not isinstance(data,dict):
                    raise ValueError("Invalid request.")
            result = await run_in_threadpool(desk.handle, data)
            return JSONResponse(result, headers={"Cache-Control":"no-store"})
        except (ValueError, KeyError) as exc:
            return JSONResponse({"error":str(exc)[:160]},409)
        except Exception:
            import logging
            logging.exception("Review unavailable")
            return JSONResponse({"error":"Planning failed. Refresh to check the last saved state."},500)

    return Starlette(routes=[
        Route("/",lambda request: FileResponse(BASE/"web/index.html")),
        Route("/api/review",api,methods=["GET","POST"]),
        Mount("/web",StaticFiles(directory=BASE/"web"))],
        middleware=[Middleware(TrustedHostMiddleware,allowed_hosts=["localhost","127.0.0.1","testserver"])])


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(create_app(BASE/"runtime"/"dashboard"),host="127.0.0.1",port=8321)
