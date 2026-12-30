"""Bounded natural-language analytics over verified planning evidence."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from typing import Any, Iterable, Mapping

from Agents.llm_provider import LLMProviderError, create_llm_provider
from Agents.china_geography_service import (
    CATALOG_VERSION,
    REGION_LABELS,
    classify_row,
    geography_region_from_text,
)

ALLOWED_GROUPS = {"province", "destination", "plan_status", "date"}
ALLOWED_METRICS = {
    "dispatch_count",
    "product_count",
    "weight_tonne",
    "average_weight_utilisation",
    "average_area_utilisation",
}
ALLOWED_INTENTS = {"analytics", "plan_explanation", "plan_comparison"}
ALLOWED_TOPICS = {"overview", "wagon_count", "balance", "constraints", "council", "strategy"}
ALLOWED_CHARTS = {"bar", "line", "table"}
GROUP_LABELS = {
    "province": "Province",
    "destination": "Destination",
    "plan_status": "Plan status",
    "date": "Plan date",
}
METRIC_LABELS = {
    "dispatch_count": "Scheduled wagons",
    "product_count": "Products",
    "weight_tonne": "Load (t)",
    "average_weight_utilisation": "Mean weight utilisation",
    "average_area_utilisation": "Mean area utilisation",
}


def _json_object(text: str) -> dict[str, Any]:
    candidate = text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", candidate, re.S)
    if fenced:
        candidate = fenced.group(1)
    else:
        start, end = candidate.find("{"), candidate.rfind("}")
        if start < 0 or end <= start:
            raise ValueError("LLM response did not contain a JSON object")
        candidate = candidate[start : end + 1]
    value = json.loads(candidate)
    if not isinstance(value, dict):
        raise ValueError("LLM query plan must be an object")
    return value


def _bounded_top_n(text: str) -> int | None:
    match = re.search(r"(?:\u524d|top)([0-9\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341\u4e24]{1,3})", text, re.I)
    if not match:
        return None
    token = match.group(1)
    if token.isdigit():
        return min(max(int(token), 1), 50)
    digits = {"\u4e00": 1, "\u4e8c": 2, "\u4e24": 2, "\u4e09": 3, "\u56db": 4, "\u4e94": 5, "\u516d": 6, "\u4e03": 7, "\u516b": 8, "\u4e5d": 9}
    if token == "\u5341":
        value = 10
    elif "\u5341" in token:
        left, right = token.split("\u5341", 1)
        value = digits.get(left, 1) * 10 + digits.get(right, 0)
    else:
        value = digits.get(token)
    return min(max(value, 1), 50) if value else None


def deterministic_query_plan(
    question: str,
    rows: Iterable[Mapping[str, Any]],
    previous_plan: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    text = "".join(question.split())
    previous = previous_plan or {}
    previous_group = str(previous.get("group_by") or "province")
    if previous_group not in ALLOWED_GROUPS:
        previous_group = "province"
    previous_metric = str(previous.get("metric") or "dispatch_count")
    if previous_metric not in ALLOWED_METRICS:
        previous_metric = "dispatch_count"
    try:
        previous_limit = min(max(int(previous.get("limit") or 10), 1), 50)
    except (TypeError, ValueError):
        previous_limit = 10
    comparison = any(word in text for word in ("\u5bf9\u6bd4\u65b9\u6848", "\u6bd4\u8f83\u65b9\u6848", "\u4e24\u4e2a\u65b9\u6848", "\u7248\u672c\u53d8\u5316", "\u524d\u540e\u65b9\u6848", "\u6700\u8fd1\u65b9\u6848"))
    explanation = any(word in text for word in ("\u4e3a\u4ec0\u4e48", "\u5f53\u524d\u65b9\u6848", "\u89e3\u91ca\u65b9\u6848", "\u7ea6\u675f", "\u5e73\u8861", "Council", "council", "\u7b56\u7565"))
    intent = "plan_comparison" if comparison else ("plan_explanation" if explanation else "analytics")
    if any(word in text for word in ("Council", "council", "\u5019\u9009")):
        topic = "council"
    elif "\u5e73\u8861" in text:
        topic = "balance"
    elif "\u7ea6\u675f" in text or "\u9a8c\u8bc1" in text:
        topic = "constraints"
    elif "\u7b56\u7565" in text or "\u7b97\u6cd5" in text:
        topic = "strategy"
    elif "\u8f66\u76ae" in text:
        topic = "wagon_count"
    else:
        topic = "overview"
    if any(word in text for word in ("\u76ee\u7684\u5730", "\u5230\u7ad9", "\u6536\u8d27\u5730", "\u57ce\u5e02")):
        group_by = "destination"
    elif any(word in text for word in ("\u65e5\u671f", "\u6bcf\u5929", "\u6bcf\u65e5", "\u8d8b\u52bf")):
        group_by = "date"
    elif any(word in text for word in ("\u72b6\u6001", "\u751f\u6548", "\u5f85\u6279\u51c6", "\u62d2\u7edd")):
        group_by = "plan_status"
    else:
        group_by = previous_group

    if "\u9762\u79ef" in text:
        metric = "average_area_utilisation"
    elif any(word in text for word in ("\u91cd\u91cf\u5229\u7528\u7387", "\u5229\u7528\u7387", "\u8f7d\u91cd\u7387", "\u8f7d\u91cd\u5229\u7528\u7387")):
        metric = "average_weight_utilisation"
    elif any(word in text for word in ("\u603b\u91cd\u91cf", "\u88c5\u8f7d\u91cd\u91cf", "\u5428\u4f4d")):
        metric = "weight_tonne"
    elif any(word in text for word in ("\u4ea7\u54c1", "\u6750\u6599", "\u8d27\u7269")):
        metric = "product_count"
    else:
        metric = previous_metric

    requested_limit = _bounded_top_n(text)
    limit = requested_limit if requested_limit is not None else previous_limit
    previous_sort = str(previous.get("sort") or "desc")
    direction = "asc" if any(word in text for word in ("\u6700\u4f4e", "\u6700\u5c11", "\u6700\u5dee", "\u4f4e\u5230\u9ad8")) else (previous_sort if previous_sort in {"asc", "desc"} else "desc")
    if any(word in text for word in ("\u6700\u9ad8", "\u6700\u591a", "\u9ad8\u5230\u4f4e")):
        direction = "desc"
    chart_type = "line" if any(word in text for word in ("\u6298\u7ebf", "\u8d8b\u52bf", "\u53d8\u5316\u66f2\u7ebf")) else ("table" if "\u8868\u683c" in text else "bar")
    known_provinces = sorted({str(row.get("province") or "") for row in rows if row.get("province")}, key=len, reverse=True)
    known_destinations = sorted({str(row.get("destination") or "") for row in rows if row.get("destination")}, key=len, reverse=True)
    filters: dict[str, str] = {}
    province = next((value for value in known_provinces if value in text or value.removesuffix("\u7701") in text), "")
    destination = next((value for value in known_destinations if value in text), "")
    if province:
        filters["province"] = province
    if destination:
        filters["destination"] = destination
    geographic_region = geography_region_from_text(text)
    if geographic_region:
        filters["geographic_region"] = geographic_region
    return {
        "intent": intent,
        "topic": topic,
        "group_by": group_by,
        "metric": metric,
        "sort": direction,
        "limit": limit,
        "filters": filters,
        "chart_type": chart_type,
    }


def _validated_plan(value: Mapping[str, Any], fallback: Mapping[str, Any]) -> dict[str, Any]:
    intent = str(value.get("intent") or fallback.get("intent") or "analytics")
    topic = str(value.get("topic") or fallback.get("topic") or "overview")
    chart_type = str(value.get("chart_type") or fallback.get("chart_type") or "bar")
    group_by = str(value.get("group_by") or fallback["group_by"])
    metric = str(value.get("metric") or fallback["metric"])
    direction = str(value.get("sort") or fallback["sort"]).lower()
    if group_by not in ALLOWED_GROUPS or metric not in ALLOWED_METRICS:
        raise ValueError("LLM selected an unsupported analytics field")
    if intent not in ALLOWED_INTENTS or topic not in ALLOWED_TOPICS or chart_type not in ALLOWED_CHARTS:
        raise ValueError("LLM selected an unsupported assistant operation")
    if direction not in {"asc", "desc"}:
        direction = "desc"
    try:
        limit = min(max(int(value.get("limit", fallback["limit"])), 1), 50)
    except (TypeError, ValueError):
        limit = int(fallback["limit"])
    filters = dict(fallback.get("filters", {}))
    if isinstance(value.get("filters"), dict):
        filters.update(value["filters"])
    clean_filters = {
        key: str(item).strip()[:120]
        for key, item in filters.items()
        if key in {"province", "destination", "plan_status", "date", "geographic_region"} and str(item).strip()
    }
    if clean_filters.get("geographic_region") not in {None, *REGION_LABELS}:
        raise ValueError("LLM selected an unknown geographic region")
    return {"intent": intent, "topic": topic, "group_by": group_by, "metric": metric, "sort": direction, "limit": limit, "filters": clean_filters, "chart_type": chart_type}


def llm_query_plan(question: str, rows: list[Mapping[str, Any]], fallback: Mapping[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    provider = create_llm_provider(prefix="ANALYTICS_LLM", timeout_seconds=20.0)
    dimensions = {
        "provinces": sorted({str(row.get("province")) for row in rows if row.get("province")})[:40],
        "destinations": sorted({str(row.get("destination")) for row in rows if row.get("destination")})[:80],
        "statuses": sorted({str(row.get("plan_status")) for row in rows if row.get("plan_status")}),
    }
    prompt = f"""You convert a Chinese business analytics question into a safe JSON query plan.
Return JSON only. Never write SQL. Use exactly this schema:
{{"intent":"analytics|plan_explanation|plan_comparison","topic":"overview|wagon_count|balance|constraints|council|strategy","group_by":"province|destination|plan_status|date","metric":"dispatch_count|product_count|weight_tonne|average_weight_utilisation|average_area_utilisation","sort":"asc|desc","limit":1-50,"filters":{{"province":"optional exact value","destination":"optional exact value","plan_status":"optional exact value","date":"optional YYYY-MM-DD","geographic_region":"optional north_of_yangtze|south_of_yangtze|yangtze_boundary|north_china|northeast|east_china|central_china|south_china|southwest|northwest|coastal"}},"chart_type":"bar|line|table"}}
Known values: {json.dumps(dimensions, ensure_ascii=False)}
Previous validated plan / deterministic context: {json.dumps(dict(fallback), ensure_ascii=False)}
Question: {question}
"""
    response = provider.invoke([
        {"role": "system", "content": "You are a bounded analytics intent parser. Output one JSON object only."},
        {"role": "user", "content": prompt},
    ])
    return _validated_plan(_json_object(response.content), fallback), response.response_metadata


def execute_query_plan(rows: Iterable[Mapping[str, Any]], plan: Mapping[str, Any]) -> list[dict[str, Any]]:
    filtered: list[Mapping[str, Any]] = []
    for row in rows:
        ordinary_filters = {key: value for key, value in plan["filters"].items() if key != "geographic_region"}
        region = plan["filters"].get("geographic_region")
        ordinary_match = all(str(row.get(key) or "") == expected for key, expected in ordinary_filters.items())
        region_match = classify_row(row, region) if region else True
        if ordinary_match and region_match is True:
            filtered.append(row)
    groups: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for row in filtered:
        key = str(row.get(plan["group_by"]) or "Unmapped")
        groups[key].append(row)
    metric = str(plan["metric"])
    result: list[dict[str, Any]] = []
    for group, items in groups.items():
        if metric == "dispatch_count":
            value = len(items)
        elif metric in {"product_count", "weight_tonne"}:
            value = sum(float(item.get(metric) or 0) for item in items)
        else:
            source_field = {
                "average_weight_utilisation": "weight_utilisation",
                "average_area_utilisation": "area_utilisation",
            }[metric]
            value = sum(float(item.get(source_field) or 0) for item in items) / max(1, len(items))
        result.append({"group": group, "value": round(value, 6), "record_count": len(items)})
    if plan.get("chart_type") == "line" and plan["group_by"] == "date":
        result.sort(key=lambda item: item["group"])
    else:
        result.sort(key=lambda item: (item["value"], item["group"]), reverse=plan["sort"] == "desc")
    return result[: int(plan["limit"])]


def _value(value: Any, digits: int = 3) -> float:
    try:
        return round(float(value or 0), digits)
    except (TypeError, ValueError):
        return 0.0


def _plan_details(plan: Mapping[str, Any], topic: str) -> tuple[str, list[dict[str, Any]]]:
    summary = plan.get("summary") or {}
    score = plan.get("score") or {}
    validation = plan.get("validation") or {}
    strategy = plan.get("strategy") or {}
    council = plan.get("council") or {}
    common = [
        {"label": "Plan version", "value": f"{plan.get('plan_id', '—')} · v{plan.get('version', 0)}"},
        {"label": "Products", "value": int(summary.get("total_products") or 0)},
        {"label": "Wagons used", "value": int(summary.get("wagon_count") or score.get("wagon_count") or 0)},
        {"label": "Mean area utilisation", "value": _value(score.get("average_area_utilisation"))},
    ]
    if topic == "balance":
        count = max(1, int(summary.get("wagon_count") or score.get("wagon_count") or 1))
        details = common[:3] + [
            {"label": "Mean longitudinal penalty", "value": _value(_value(score.get("front_rear_balance_penalty"), 6) / count, 6)},
            {"label": "Mean lateral penalty", "value": _value(_value(score.get("left_right_balance_penalty"), 6) / count, 6)},
            {"label": "Mean diagonal penalty", "value": _value(_value(score.get("diagonal_balance_penalty"), 6) / count, 6)},
        ]
        answer = "The final score measures longitudinal, lateral and diagonal balance; it is not an estimate by  LLM ."
    elif topic == "constraints":
        details = common[:3] + [
            {"label": "Independent validation", "value": "PASS" if validation.get("is_valid") else "CHECK"},
            {"label": "Violations", "value": int(validation.get("violation_count") or 0)},
            {"label": "Overload / Out of bounds / Overlap", "value": f"{int(validation.get('overweight_violation_count') or 0)} / {int(validation.get('boundary_violation_count') or 0)} / {int(validation.get('overlap_violation_count') or 0)}"},
        ]
        answer = "Approval requires full product coverage, valid weights and dimensions, and no overlaps or boundary violations."
    elif topic == "council":
        details = common[:3] + [
            {"label": "Council  selection", "value": council.get("selected_candidate") or "Disabled"},
            {"label": "Candidate strategies", "value": council.get("selected_strategy") or strategy.get("applied_strategy") or "—"},
            {"label": "Runner-up", "value": council.get("runner_up") or "—"},
        ]
        answer = "Council  evaluates candidates passing  SafetyAgent  for efficiency, balance, operations and time. These are recorded results."
    elif topic == "strategy":
        details = common + [
            {"label": "Requested strategy", "value": strategy.get("requested_strategy") or "—"},
            {"label": "Applied strategy", "value": strategy.get("applied_strategy") or "—"},
            {"label": "Objective", "value": _value(score.get("objective_score"), 2)},
        ]
        answer = "LLM and rule suggestions are bounded, optimised and independently validated."
    else:
        details = common + [
            {"label": "Weight utilisation", "value": _value(score.get("average_weight_utilisation"))},
            {"label": "Independent validation", "value": "PASS" if validation.get("is_valid") else "CHECK"},
            {"label": "Applied strategy", "value": strategy.get("applied_strategy") or "—"},
        ]
        answer = "Latest verified plan, based on stored evidence."
    return answer, details


def _comparison_details(plans: list[Mapping[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    if len(plans) < 2:
        return "Only one verified plan is available. Comparison requires two.", []
    current, previous = plans[0], plans[1]
    metrics = [
        ("Products", "total_products", "summary"),
        ("Wagon count", "wagon_count", "summary"),
        ("Mean area utilisation", "average_area_utilisation", "score"),
        ("Objective", "objective_score", "score"),
        ("Violations", "violation_count", "validation"),
    ]
    details: list[dict[str, Any]] = []
    for label, key, section in metrics:
        before = _value((previous.get(section) or {}).get(key))
        after = _value((current.get(section) or {}).get(key))
        details.append({"label": label, "before": before, "after": after, "delta": round(after - before, 6)})
    def short_id(value: Any) -> str:
        text = str(value or "—")
        return f"{text[:13]}…{text[-4:]}" if len(text) > 20 else text
    answer = f"Latest two verified plans: {short_id(previous.get('plan_id'))} v{previous.get('version')} → {short_id(current.get('plan_id'))} v{current.get('version')}. Differences calculated by the backend."
    return answer, details


def answer_analytics_question(
    question: str,
    dashboard: Mapping[str, Any],
    *,
    plan_evidence: list[Mapping[str, Any]] | None = None,
    previous_query_plan: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    rows = list(dashboard.get("_query_dispatches") or dashboard.get("recent_dispatches") or [])
    fallback = _validated_plan(
        deterministic_query_plan(question, rows, previous_query_plan),
        {
            "intent": "analytics", "topic": "overview", "group_by": "province",
            "metric": "dispatch_count", "sort": "desc", "limit": 10,
            "filters": {}, "chart_type": "bar",
        },
    )
    source = "deterministic_fallback"
    provider_metadata: dict[str, Any] = {}
    fallback_reason = ""
    try:
        plan, provider_metadata = llm_query_plan(question, rows, fallback)
        source = "llm_validated"
    except (LLMProviderError, ValueError, json.JSONDecodeError) as error:
        plan = fallback
        fallback_reason = getattr(error, "code", type(error).__name__)
    results = execute_query_plan(rows, plan) if plan["intent"] == "analytics" else []
    metric_label = METRIC_LABELS[plan["metric"]]
    group_label = GROUP_LABELS[plan["group_by"]]
    details: list[dict[str, Any]] = []
    evidence_plans = list(plan_evidence or [])
    if plan["intent"] == "plan_explanation":
        if evidence_plans:
            summary, details = _plan_details(evidence_plans[0], plan["topic"])
        else:
            summary = "No verified plan available."
    elif plan["intent"] == "plan_comparison":
        summary, details = _comparison_details(evidence_plans)
    elif results:
        leader = results[0]
        unit = "%" if "utilisation" in plan["metric"] else {
            "weight_tonne": "  t", "dispatch_count": "  wagons", "product_count": "  items"
        }.get(plan["metric"], "")
        display_value = f"{leader['value'] * 100:.1f}" if "utilisation" in plan["metric"] else f"{leader['value']:g}"
        geographic_region = plan["filters"].get("geographic_region")
        if geographic_region:
            total = sum(item["value"] for item in results) if plan["metric"] in {"dispatch_count", "product_count", "weight_tonne"} else None
            total_unit = {"weight_tonne": "  t", "dispatch_count": "  scheduled wagons", "product_count": "  products"}.get(plan["metric"], "")
            total_text = f", total  {total:g}{total_unit}" if total is not None else ""
            group_noun = "Destination city" if plan["group_by"] == "destination" else "Group"
            summary = f"Versioned geographic lookup found  {len(results)}  {REGION_LABELS[geographic_region]}{group_noun}{total_text}; {leader['group']} {metric_label}:  {display_value}{unit}."
        else:
            summary = f"In the current scope, {leader['group']} {metric_label}:  {display_value}{unit}. Returned  {len(results)}  groups."
    else:
        summary = "No verified wagons match the filters."
    geographic_region = plan["filters"].get("geographic_region")
    geography_resolution = None
    if geographic_region:
        states = [classify_row(row, geographic_region) for row in rows]
        geography_resolution = {
            "catalog_version": CATALOG_VERSION,
            "region": geographic_region,
            "region_label": REGION_LABELS[geographic_region],
            "matched_record_count": sum(value is True for value in states),
            "excluded_record_count": sum(value is False for value in states),
            "unresolved_record_count": sum(value is None for value in states),
            "policy": "City data takes priority. Ambiguous locations are not inferred.",
        }
    return {
        "answer": summary,
        "response_kind": plan["intent"],
        "query_plan": plan,
        "interpretation_source": source,
        "fallback_reason": fallback_reason or None,
        "provider": provider_metadata.get("provider"),
        "model": provider_metadata.get("model"),
        "columns": [
            {"key": "group", "label": group_label, "format": "text"},
            {"key": "value", "label": metric_label, "format": "percent" if "utilisation" in plan["metric"] else "number"},
            {"key": "record_count", "label": "Wagons included", "format": "integer"},
        ],
        "rows": results,
        "chart": {"type": plan["chart_type"], "category_key": "group", "value_key": "value"},
        "details": details,
        "geography_resolution": geography_resolution,
        "evidence": {
            "data_source": dashboard.get("data_source"),
            "plan_count": dashboard.get("summary", {}).get("plan_count", 0),
            "dispatch_record_count": len(rows),
            "generated_at": dashboard.get("generated_at"),
            "scope_note": "Verified planned wagons only, not actual dispatches.",
        },
    }
