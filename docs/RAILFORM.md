# Railform | CSIT321 integration demo

Use Python 3.12, install requirements-dashboard.txt, then run
`python dashboard.py`. Open http://127.0.0.1:8321/ in a browser.
Run a single process. Windows users can use StartDemo.cmd.
Stop the foreground server with Ctrl+C.

## Demonstration

1. Compare candidate scores and inspect a wagon. Illustrations show counts;
   Inspect wagon gives actual solver coordinates in millimetres.
2. Approve the selected plan. Select W002 and report a wagon outage.
3. Compare affected coils with potentially preserved wagons. Confirm to run
   the full optimiser. Check the new IDs, unchanged cargo sets and validation.
4. Review the successor manually. Return requires a note. Activity log
   retains previous decisions. New batch replaces the current working view.
5. If planning fails after an outage, refresh and retry the stored event.

## Integration

```mermaid
flowchart TD
  UI[English dashboard] --> API[Starlette review API]
  API --> PS[PlanningService]
  PS --> C[MultiAgentCouncil]
  C --> V[Independent validator]
  V --> H[Human review]
  H -->|Return| R[Rejected]
  H -->|Approve| A[Active version]
  A --> I[ChangeImpactAgent]
  I --> RS[ReplanningService]
  RS --> PS
  API --> DB[(SQLite and plan artifacts)]
```

GET /api/review returns the current version, checks, placements and history.
POST JSON to the same route with X-Review: local and the current id, version,
status and action. Use new with count (8-32), approve or return with actor and
note, preview or disable with actor and wagon, or retry with actor.
Conflicting state returns 409. A preview never reserves an event. A failure
blocks further approvals on the desk. The repository keeps the parent active
until its successor is approved. Do not use this workspace to dispatch cargo.

The web adapter uses the upstream Council decision and repository approval
operations directly rather than duplicating desktop review records. Demo data
is isolated in runtime/dashboard. The workflow uses synthetic Sydney batches
and self-reported reviewer names, not production authentication or external
team deployments. Do not expose the service to a network.

Run `python -m pytest -q tests/test_dashboard.py tests/test_plan_review.py tests/test_validation_agent.py tests/test_multi_agent_council.py`.
Create runtime/test_tmp first if absent. The integration tests exercise real
services in temporary directories without changing the demonstration.
