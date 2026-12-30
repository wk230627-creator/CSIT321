"""Local, synthetic CSIT321 review demo. Run python kai_demo.py."""
import json
import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from Agents.plan_review import PlanReviewAgent

PLAN = "SL-321"
MATERIALS = [f"S{i:02}" for i in range(1, 7)]


def candidates():
    result = []
    for name, capacity in [("Standard", 2), ("Compact", 3), ("Overlap", 3)]:
        wagons = []
        for i in range(0, 6, capacity):
            products = [dict(material_no=m, product_id=m, destination="A",
                             x=0 if name == "Overlap" else j * 1000, y=0,
                             placed_length=1000, placed_width=1000, weight=10)
                        for j, m in enumerate(MATERIALS[i:i+capacity])]
            wagons.append(dict(wagon_id=f"W{len(wagons)+1:02}", length=3000,
                               width=1000, max_weight=60, current_weight=10*capacity,
                               products=products))
        solution = dict(wagons=wagons, wagon_summary=dict(
            wagon_count=len(wagons), average_area_utilisation=capacity/3),
            # Equal-weight cargo fills the first 2 or all 3 longitudinal slots.
            final_solution_score=dict(wagon_count=len(wagons),
                front_rear_balance_penalty=len(wagons)*(3-capacity)/capacity),
            input_summary={"destinations": ["A"]})
        result.append(dict(agent_name=name, selected_strategy=name, status="completed",
                           runtime_seconds=0.5, solution=solution))
    return result


def main():
    db = sqlite3.connect(Path.home() / "csit321-review-demo.sqlite3")
    agent = PlanReviewAgent(db)
    root = tk.Tk()
    root.title("CSIT321  |  Steel loading review")
    root.configure(bg="#f3f6f7")
    root.option_add("*Font", "{Segoe UI} 10")
    actor = tk.StringVar(value="Kai Wu")
    comment = tk.StringVar()
    panel = tk.Frame(root, bg="white", padx=24, pady=14)
    panel.pack(padx=14, pady=14, fill="both", expand=True)

    def line(text, title=False, color="#17354a"):
        tk.Label(panel, text=text, fg=color, bg="white", anchor="w",
                 font=("Segoe UI", 12 if title else 10,
                       "bold" if title else "normal")).pack(fill="x", pady=3)

    def new():
        old = agent.current(PLAN)
        agent.submit(PLAN, old[0]+1 if old else 1, candidates(), MATERIALS)
        comment.set("")
        render()

    def render():
        for child in panel.winfo_children():
            child.destroy()
        v, status, data = agent.current(PLAN)
        def act(action, note):
            try:
                agent.act(PLAN, v, actor.get(), action, note)
            except ValueError as exc:
                messagebox.showerror("Review", str(exc))
            render()

        line(f"Steel loading review    /    {PLAN}    v{v}       {status}     ·    Demo data", True)
        line("01    Independent decision    /    Council", True, "#00746d")
        for name, check in data["checks"].items():
            e = check["EfficiencyAgent"]
            score = check["CoordinatorAgent"]["final_score"]
            label = "Veto: overlapping cargo" if check["SafetyAgent"]["veto"] else f"Passed      Score {score:.4f}"
            line(f"{name:12}     {e['wagon_count']} wagons     Utilisation {e['average_area_utilisation']:.0%}       {label}")
        winner = data["selection"]["selected_candidate"]
        balance = data["checks"][winner]["BalanceAgent"]["score"]
        line(f"Recommended:  {winner} passed validation and ranked first. Balance:  {balance:.3f}.")
        for w in data["solution"]["wagons"]:
            line(w["wagon_id"]+"      |      "+"      |      ".join(p["material_no"] for p in w["products"]))
        line("02    Human review", True, "#00746d")
        row = ttk.Frame(panel)
        row.pack(fill="x")
        def button(label, callback, enabled=True):
            ttk.Button(row, text=label, command=callback,
                       state="normal" if enabled else "disabled").pack(side="left", padx=3)
        for label, var, width in [("Reviewer",actor,12),("Comment",comment,20)]:
            ttk.Label(row,text=label).pack(side="left")
            ttk.Entry(row,textvariable=var,width=width).pack(side="left")
        button("Approve", lambda: act("APPROVED",comment.get()), status=="PENDING")
        button("Return", lambda: act("REJECTED",comment.get()), status=="PENDING")
        line("03    Change impact", True, "#00746d")
        row = ttk.Frame(panel)
        row.pack(fill="x")
        for w in data["solution"]["wagons"]:
            wid = w["wagon_id"]
            button("Disable  "+wid+" ", lambda x=wid: act("DISABLE",x),status in ("APPROVED","PENDING"))
        button("New simulation",new)
        logs = db.execute("SELECT version,recorded,actor,action,note FROM review_log "
                          "WHERE plan=? ORDER BY id DESC LIMIT 4",(PLAN,)).fetchall()
        if status=="SUPERSEDED":
            impact=json.loads(logs[0][-1])
            line("Reassign: "+", ".join(impact["event"]["affected_product_ids"]) +
                 "     Keep: "+", ".join(impact["preserve"])+"     Plan invalidated",True,"#ab4315")
            button("View handoff",lambda: messagebox.showinfo("ReplanningCommand",json.dumps(impact["command"],indent=2)))
        line("Review history    /    UTC",True)
        for version,ts,who,event,note in logs:
            line(f"{ts}    v{version}    {who}    {event}    "+(note[:24] if event!="SUPERSEDED" else ""))
    if agent.current(PLAN):
        render()
    else:
        new()
    root.mainloop()


if __name__ == "__main__":
    main()
