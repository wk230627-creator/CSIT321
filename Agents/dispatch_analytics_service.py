"""Read-only operational analytics derived from persisted, validated plans."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Mapping

PROVINCES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("110000", "\u5317\u4eac\u5e02", ("\u5317\u4eac", "Beijing")),
    ("120000", "\u5929\u6d25\u5e02", ("\u5929\u6d25", "Tianjin")),
    ("130000", "\u6cb3\u5317\u7701", ("\u6cb3\u5317", "\u77f3\u5bb6\u5e84", "\u5510\u5c71", "\u79e6\u7687\u5c9b", "\u4fdd\u5b9a", "\u90af\u90f8", "Hebei")),
    ("140000", "\u5c71\u897f\u7701", ("\u5c71\u897f", "\u592a\u539f", "\u5927\u540c", "\u957f\u6cbb", "\u4e34\u6c7e", "Shanxi")),
    ("150000", "\u5185\u8499\u53e4\u81ea\u6cbb\u533a", ("\u5185\u8499\u53e4", "\u547c\u548c\u6d69\u7279", "\u5305\u5934", "\u9102\u5c14\u591a\u65af", "Inner Mongolia")),
    ("210000", "\u8fbd\u5b81\u7701", ("\u8fbd\u5b81", "\u6c88\u9633", "\u5927\u8fde", "\u978d\u5c71", "\u8425\u53e3", "Liaoning")),
    ("220000", "\u5409\u6797\u7701", ("\u5409\u6797", "\u957f\u6625", "\u56db\u5e73", "Jilin")),
    ("230000", "\u9ed1\u9f99\u6c5f\u7701", ("\u9ed1\u9f99\u6c5f", "\u54c8\u5c14\u6ee8", "\u5927\u5e86", "\u9f50\u9f50\u54c8\u5c14", "Heilongjiang")),
    ("310000", "\u4e0a\u6d77\u5e02", ("\u4e0a\u6d77", "Shanghai")),
    ("320000", "\u6c5f\u82cf\u7701", ("\u6c5f\u82cf", "\u5357\u4eac", "\u82cf\u5dde", "\u65e0\u9521", "\u5e38\u5dde", "\u5f90\u5dde", "\u5357\u901a", "Jiangsu")),
    ("330000", "\u6d59\u6c5f\u7701", ("\u6d59\u6c5f", "\u676d\u5dde", "\u5b81\u6ce2", "\u6e29\u5dde", "\u5609\u5174", "\u7ecd\u5174", "\u91d1\u534e", "\u5317\u4ed1", "Zhejiang")),
    ("340000", "\u5b89\u5fbd\u7701", ("\u5b89\u5fbd", "\u5408\u80a5", "\u829c\u6e56", "\u9a6c\u978d\u5c71", "\u868c\u57e0", "Anhui")),
    ("350000", "\u798f\u5efa\u7701", ("\u798f\u5efa", "\u798f\u5dde", "\u53a6\u95e8", "\u6cc9\u5dde", "\u6f33\u5dde", "Fujian")),
    ("360000", "\u6c5f\u897f\u7701", ("\u6c5f\u897f", "\u5357\u660c", "\u4e5d\u6c5f", "\u8d63\u5dde", "Jiangxi")),
    ("370000", "\u5c71\u4e1c\u7701", ("\u5c71\u4e1c", "\u6d4e\u5357", "\u9752\u5c9b", "\u70df\u53f0", "\u6f4d\u574a", "\u4e34\u6c82", "\u65e5\u7167", "Shandong")),
    ("410000", "\u6cb3\u5357\u7701", ("\u6cb3\u5357", "\u90d1\u5dde", "\u6d1b\u9633", "\u5b89\u9633", "\u65b0\u4e61", "Henan")),
    ("420000", "\u6e56\u5317\u7701", ("\u6e56\u5317", "\u6b66\u6c49", "\u9ec4\u77f3", "\u5b9c\u660c", "\u8944\u9633", "\u8346\u5dde", "Hubei")),
    ("430000", "\u6e56\u5357\u7701", ("\u6e56\u5357", "\u957f\u6c99", "\u682a\u6d32", "\u6e58\u6f6d", "\u8861\u9633", "Hunan")),
    ("440000", "\u5e7f\u4e1c\u7701", ("\u5e7f\u4e1c", "\u5e7f\u5dde", "\u6df1\u5733", "\u4e1c\u839e", "\u5e38\u5e73", "\u4f5b\u5c71", "\u60e0\u5dde", "\u73e0\u6d77", "Guangdong")),
    ("450000", "\u5e7f\u897f\u58ee\u65cf\u81ea\u6cbb\u533a", ("\u5e7f\u897f", "\u5357\u5b81", "\u67f3\u5dde", "\u6842\u6797", "\u9632\u57ce\u6e2f", "Guangxi")),
    ("460000", "\u6d77\u5357\u7701", ("\u6d77\u5357", "\u6d77\u53e3", "\u4e09\u4e9a", "Hainan")),
    ("500000", "\u91cd\u5e86\u5e02", ("\u91cd\u5e86", "\u5510\u5bb6\u6cb1", "Chongqing")),
    ("510000", "\u56db\u5ddd\u7701", ("\u56db\u5ddd", "\u6210\u90fd", "\u7ef5\u9633", "\u6500\u679d\u82b1", "\u5b9c\u5bbe", "Sichuan")),
    ("520000", "\u8d35\u5dde\u7701", ("\u8d35\u5dde", "\u8d35\u9633", "\u9075\u4e49", "\u516d\u76d8\u6c34", "Guizhou")),
    ("530000", "\u4e91\u5357\u7701", ("\u4e91\u5357", "\u6606\u660e", "\u738b\u5bb6\u8425", "\u66f2\u9756", "\u7389\u6eaa", "Yunnan")),
    ("540000", "\u897f\u85cf\u81ea\u6cbb\u533a", ("\u897f\u85cf", "\u62c9\u8428", "Tibet", "Xizang")),
    ("610000", "\u9655\u897f\u7701", ("\u9655\u897f", "\u897f\u5b89", "\u5b9d\u9e21", "\u6986\u6797", "Shaanxi")),
    ("620000", "\u7518\u8083\u7701", ("\u7518\u8083", "\u5170\u5dde", "\u5609\u5cea\u5173", "Gansu")),
    ("630000", "\u9752\u6d77\u7701", ("\u9752\u6d77", "\u897f\u5b81", "Qinghai")),
    ("640000", "\u5b81\u590f\u56de\u65cf\u81ea\u6cbb\u533a", ("\u5b81\u590f", "\u94f6\u5ddd", "Ningxia")),
    ("650000", "\u65b0\u7586\u7ef4\u543e\u5c14\u81ea\u6cbb\u533a", ("\u65b0\u7586", "\u4e4c\u9c81\u6728\u9f50", "\u5e93\u5c14\u52d2", "Xinjiang")),
    ("710000", "\u53f0\u6e7e\u7701", ("\u53f0\u6e7e", "\u53f0\u5317", "\u9ad8\u96c4", "Taiwan")),
    ("810000", "\u9999\u6e2f\u7279\u522b\u884c\u653f\u533a", ("\u9999\u6e2f", "Hong Kong")),
    ("820000", "\u6fb3\u95e8\u7279\u522b\u884c\u653f\u533a", ("\u6fb3\u95e8", "Macao", "Macau")),
)


def resolve_china_province(destination: str) -> tuple[str, str] | None:
    """Return deterministic province code/name without inventing an assignment."""
    normalised = "".join(str(destination or "").split()).casefold()
    if not normalised:
        return None
    matches: list[tuple[int, str, str]] = []
    for code, name, aliases in PROVINCES:
        for alias in (name, *aliases):
            candidate = "".join(alias.split()).casefold()
            if candidate and candidate in normalised:
                matches.append((len(candidate), code, name))
    if not matches:
        return None
    _, code, name = max(matches)
    return code, name


def _number(value: Any, default: float = 0.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return default
    return number if number == number else default


def _empty_bucket(code: str, name: str) -> dict[str, Any]:
    return {
        "adcode": code,
        "province": name,
        "dispatch_count": 0,
        "product_count": 0,
        "weight_tonne": 0.0,
        "weight_utilisation_sum": 0.0,
        "area_utilisation_sum": 0.0,
        "plan_ids": set(),
        "destinations": set(),
    }


def _solution_path(plan: Mapping[str, Any]) -> Path:
    payload = plan.get("payload") or {}
    candidate = payload.get("solution_path") or Path(str(plan.get("run_dir", ""))) / "loading_solution.json"
    path = Path(str(candidate)).resolve()
    if path.name != "loading_solution.json":
        raise ValueError("Unexpected solution artifact name")
    return path


def _read_solution(plan: Mapping[str, Any]) -> dict[str, Any]:
    path = _solution_path(plan)
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or not isinstance(value.get("wagons"), list):
        raise ValueError("Invalid loading solution structure")
    return value


def _finalise_bucket(bucket: Mapping[str, Any]) -> dict[str, Any]:
    dispatches = int(bucket["dispatch_count"])
    return {
        "adcode": bucket.get("adcode"),
        "province": bucket.get("province"),
        "destination": bucket.get("destination"),
        "dispatch_count": dispatches,
        "product_count": int(bucket["product_count"]),
        "weight_tonne": round(_number(bucket["weight_tonne"]), 3),
        "average_weight_utilisation": round(_number(bucket["weight_utilisation_sum"]) / dispatches, 6) if dispatches else 0.0,
        "average_area_utilisation": round(_number(bucket["area_utilisation_sum"]) / dispatches, 6) if dispatches else 0.0,
        "plan_count": len(bucket["plan_ids"]),
        "destinations": sorted(bucket["destinations"]),
    }


def build_dispatch_dashboard(plans: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Aggregate real wagon assignments while retaining unmapped destinations."""
    province_buckets = {code: _empty_bucket(code, name) for code, name, _ in PROVINCES}
    unmapped: dict[str, dict[str, Any]] = {}
    trend: dict[str, dict[str, Any]] = defaultdict(lambda: {"dispatch_count": 0, "product_count": 0, "weight_tonne": 0.0})
    recent_dispatches: list[dict[str, Any]] = []
    included_plan_ids: set[str] = set()
    skipped_plans: list[dict[str, str]] = []

    for plan in plans:
        plan_id = str(plan.get("plan_id") or "")
        try:
            solution = _read_solution(plan)
            if not bool((solution.get("validation_summary") or {}).get("is_valid")):
                raise ValueError("Plan is not independently validated")
        except (OSError, ValueError, json.JSONDecodeError) as error:
            skipped_plans.append({"plan_id": plan_id, "reason": str(error)})
            continue

        included_plan_ids.add(plan_id)
        timestamp = str(plan.get("updated_at") or plan.get("created_at") or "")
        day = timestamp[:10] if len(timestamp) >= 10 else "unknown"
        for wagon in solution.get("wagons") or []:
            products = wagon.get("products") or []
            destination = str(wagon.get("destination") or "").strip()
            if not destination:
                destinations = {str(item.get("destination") or "").strip() for item in products}
                destination = next(iter(destinations)) if len(destinations) == 1 else "\u672a\u6307\u5b9a"
            weight = _number(wagon.get("current_weight_tonne"))
            if not weight and wagon.get("current_weight") is not None:
                weight = _number(wagon.get("current_weight")) / 1000.0
            capacity = _number(wagon.get("max_weight_tonne"))
            if not capacity and wagon.get("max_weight") is not None:
                capacity = _number(wagon.get("max_weight")) / 1000.0
            weight_utilisation = min(max(weight / capacity, 0.0), 1.0) if capacity else 0.0
            area_utilisation = min(max(_number(wagon.get("area_utilisation")), 0.0), 1.0)
            province = resolve_china_province(destination)
            if province:
                code, name = province
                bucket = province_buckets[code]
            else:
                bucket = unmapped.setdefault(
                    destination or "\u672a\u6307\u5b9a",
                    {
                        **_empty_bucket("", ""),
                        "destination": destination or "\u672a\u6307\u5b9a",
                    },
                )
                code, name = "", ""

            bucket["dispatch_count"] += 1
            bucket["product_count"] += len(products)
            bucket["weight_tonne"] += weight
            bucket["weight_utilisation_sum"] += weight_utilisation
            bucket["area_utilisation_sum"] += area_utilisation
            bucket["plan_ids"].add(plan_id)
            bucket["destinations"].add(destination or "\u672a\u6307\u5b9a")

            trend[day]["dispatch_count"] += 1
            trend[day]["product_count"] += len(products)
            trend[day]["weight_tonne"] += weight
            recent_dispatches.append(
                {
                    "plan_id": plan_id,
                    "plan_version": int(plan.get("version") or 0),
                    "plan_status": str(plan.get("status") or "unknown"),
                    "updated_at": timestamp,
                    "date": day,
                    "wagon_id": str(wagon.get("wagon_id") or ""),
                    "destination": destination or "\u672a\u6307\u5b9a",
                    "province_adcode": code or None,
                    "province": name or None,
                    "product_count": len(products),
                    "weight_tonne": round(weight, 3),
                    "weight_utilisation": round(weight_utilisation, 6),
                    "area_utilisation": round(area_utilisation, 6),
                }
            )

    provinces = [_finalise_bucket(province_buckets[code]) for code, _, _ in PROVINCES]
    unmapped_values = sorted(
        (_finalise_bucket(item) for item in unmapped.values()),
        key=lambda item: (-item["dispatch_count"], item["destination"]),
    )
    dispatch_count = sum(item["dispatch_count"] for item in provinces) + sum(item["dispatch_count"] for item in unmapped_values)
    product_count = sum(item["product_count"] for item in provinces) + sum(item["product_count"] for item in unmapped_values)
    weight_tonne = sum(item["weight_tonne"] for item in provinces) + sum(item["weight_tonne"] for item in unmapped_values)
    weight_utilisation_sum = sum(item["average_weight_utilisation"] * item["dispatch_count"] for item in provinces + unmapped_values)
    area_utilisation_sum = sum(item["average_area_utilisation"] * item["dispatch_count"] for item in provinces + unmapped_values)
    mapped_dispatch_count = sum(item["dispatch_count"] for item in provinces)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "data_source": "persisted_plan_database_and_loading_solution_artifacts",
        "semantics": {
            "dispatch_count": "planned_wagon_assignments",
            "time_axis": "plan_updated_at",
            "execution_confirmation_included": False,
        },
        "summary": {
            "plan_count": len(included_plan_ids),
            "dispatch_count": dispatch_count,
            "product_count": product_count,
            "weight_tonne": round(weight_tonne, 3),
            "average_weight_utilisation": round(weight_utilisation_sum / dispatch_count, 6) if dispatch_count else 0.0,
            "average_area_utilisation": round(area_utilisation_sum / dispatch_count, 6) if dispatch_count else 0.0,
            "mapped_dispatch_count": mapped_dispatch_count,
            "unmapped_dispatch_count": dispatch_count - mapped_dispatch_count,
            "mapped_rate": round(mapped_dispatch_count / dispatch_count, 6) if dispatch_count else 0.0,
            "skipped_plan_count": len(skipped_plans),
        },
        "provinces": provinces,
        "unmapped_destinations": unmapped_values,
        "trend": [
            {"date": day, **{key: round(value, 3) if key == "weight_tonne" else value for key, value in values.items()}}
            for day, values in sorted(trend.items())
        ],
        "recent_dispatches": sorted(recent_dispatches, key=lambda item: item["updated_at"], reverse=True)[:50],
        # Internal full record set for the bounded analytics assistant.  The
        # public dashboard endpoint removes this field before serialisation.
        "_query_dispatches": sorted(recent_dispatches, key=lambda item: item["updated_at"], reverse=True),
        "skipped_plans": skipped_plans,
    }
