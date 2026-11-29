"""Project tracking (plan section 9): SPI per project every day, reaction ladder, late-delivery alert.

    SPI            = earned value / planned value        (progress reported by the tracker / time elapsed)
    projected_day  = today + remaining work / recent speed   (never earlier than the tracker's own estimate)

    normal      SPI >= planning.spi_normal and projected <= promised
    vigilance   planning.spi_alert <= SPI < planning.spi_normal            -> Delivery replans
    alert       SPI < planning.spi_alert or projected_day > promised_day  -> Delivery warns the client
    critical    overrun > planning.critical_overrun of the promised duration -> board (done by Delivery)

Pure code, no LLM. The review emits ONE event `project_alert` per project whenever its level or projected
day changes (trusted payload computed here, source "calc:planning"), which Delivery can handle like a
`project_update` carrying `projected_day`. Thresholds live in policy/constitution.yaml (`planning:`).
"""
from __future__ import annotations

import math
from typing import Any

from contracts import CompanyState, Event, trusted

SOURCE = "calc:planning"


def _level(spi: float | None, projected: int | None, promised: int | None, start: int, state: CompanyState) -> str:
    normal = float(state.policy("planning.spi_normal", 0.95))
    alert = float(state.policy("planning.spi_alert", 0.85))
    overrun_max = float(state.policy("planning.critical_overrun", 0.20))
    late = projected is not None and promised is not None and projected > promised
    if late and promised > start and (projected - promised) / (promised - start) > overrun_max:
        return "critical"
    if late or (spi is not None and spi < alert):
        return "alert"
    if spi is not None and spi < normal:
        return "vigilance"
    return "normal"


def evaluate_project(project: dict[str, Any], reports: list[dict[str, Any]], day: int,
                     state: CompanyState) -> dict[str, Any] | None:
    """SPI, projected day and level of one running project; None if the tracker has reported nothing yet."""
    if not reports:
        return None
    start, duration = int(project["start_day"]), max(1, int(project["duration"]))
    last = reports[-1]
    earned = float(last["progress"])
    planned = min(max((day - start) / duration, 0.0), 1.0) * 100
    spi = round(earned / planned, 3) if planned > 0 else None
    # recent speed: last two reports, else since the start
    if len(reports) >= 2 and reports[-1]["day"] > reports[-2]["day"]:
        speed = (reports[-1]["progress"] - reports[-2]["progress"]) / (reports[-1]["day"] - reports[-2]["day"])
    else:
        speed = earned / max(last["day"] - start, 1)
    if earned >= 100:
        projected: int | None = day
    elif speed > 0:
        projected = last["day"] + math.ceil((100 - earned) / speed)  # work left as of the report
    else:
        projected = None
    if last.get("reported_projected") is not None:  # the tracker's own estimate is never ignored
        projected = max(projected or 0, int(last["reported_projected"]))
    promised = project.get("promised_day")
    return {"project_id": project["project_id"], "day": day, "spi": spi, "earned": earned,
            "planned": round(planned, 1), "projected_day": projected, "promised_day": promised,
            "level": _level(spi, projected, promised, start, state)}


def review(state, day: int) -> list[Event]:
    """Daily review of every running project. Stores the status and returns the alerts to deliver."""
    projects = state.query(
        "SELECT p.project_id, p.start_day, p.duration, q.delivery_day AS promised_day "
        "FROM projects p LEFT JOIN quotes q ON q.quote_id = p.quote_id WHERE p.status = 'running' "
        "ORDER BY p.project_id")
    events: list[Event] = []
    for pr in projects:
        reports = state.query("SELECT day, progress, reported_projected FROM project_progress "
                              "WHERE project_id=? ORDER BY day, rowid", [pr["project_id"]])
        res = evaluate_project(pr, reports, day, state)
        if res is None:
            continue
        before = state.query("SELECT level, projected_day FROM project_status WHERE project_id=?",
                             [pr["project_id"]])
        state.save_project_status(res)
        changed = not before or before[0]["level"] != res["level"] or before[0]["projected_day"] != res["projected_day"]
        if res["level"] != "normal" and changed:
            keys = ("project_id", "level", "spi", "projected_day", "promised_day")
            payload = {k: trusted(res[k], SOURCE) for k in keys if res[k] is not None}
            events.append(Event(id=f"project_alert-{pr['project_id']}-{day}", sim_day=day, kind="project_alert",
                                payload=payload))
    return events
