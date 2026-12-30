"""Versioned, deterministic geography catalogue for operational analytics.

The catalogue deliberately returns ``None`` where province-level evidence is
not precise enough (for example provinces crossed by the Yangtze).  This keeps
the analytics assistant from inventing a city-side classification.
"""

from __future__ import annotations

from typing import Any, Mapping

CATALOG_VERSION = "china-operational-geography-v1"

REGION_LABELS = {
    "north_of_yangtze": "\u957f\u6c5f\u4ee5\u5317",
    "south_of_yangtze": "\u957f\u6c5f\u4ee5\u5357",
    "yangtze_boundary": "\u957f\u6c5f\u6cbf\u7ebf\u6216\u8de8\u6c5f\u57ce\u5e02",
    "north_china": "\u534e\u5317",
    "northeast": "\u4e1c\u5317",
    "east_china": "\u534e\u4e1c",
    "central_china": "\u534e\u4e2d",
    "south_china": "\u534e\u5357",
    "southwest": "\u897f\u5357",
    "northwest": "\u897f\u5317",
    "coastal": "\u6cbf\u6d77\u5730\u533a",
}

REGION_PROVINCES = {
    "north_china": {"\u5317\u4eac\u5e02", "\u5929\u6d25\u5e02", "\u6cb3\u5317\u7701", "\u5c71\u897f\u7701", "\u5185\u8499\u53e4\u81ea\u6cbb\u533a"},
    "northeast": {"\u8fbd\u5b81\u7701", "\u5409\u6797\u7701", "\u9ed1\u9f99\u6c5f\u7701"},
    "east_china": {"\u4e0a\u6d77\u5e02", "\u6c5f\u82cf\u7701", "\u6d59\u6c5f\u7701", "\u5b89\u5fbd\u7701", "\u798f\u5efa\u7701", "\u6c5f\u897f\u7701", "\u5c71\u4e1c\u7701"},
    "central_china": {"\u6cb3\u5357\u7701", "\u6e56\u5317\u7701", "\u6e56\u5357\u7701"},
    "south_china": {"\u5e7f\u4e1c\u7701", "\u5e7f\u897f\u58ee\u65cf\u81ea\u6cbb\u533a", "\u6d77\u5357\u7701", "\u9999\u6e2f\u7279\u522b\u884c\u653f\u533a", "\u6fb3\u95e8\u7279\u522b\u884c\u653f\u533a"},
    "southwest": {"\u91cd\u5e86\u5e02", "\u56db\u5ddd\u7701", "\u8d35\u5dde\u7701", "\u4e91\u5357\u7701", "\u897f\u85cf\u81ea\u6cbb\u533a"},
    "northwest": {"\u9655\u897f\u7701", "\u7518\u8083\u7701", "\u9752\u6d77\u7701", "\u5b81\u590f\u56de\u65cf\u81ea\u6cbb\u533a", "\u65b0\u7586\u7ef4\u543e\u5c14\u81ea\u6cbb\u533a"},
    "coastal": {"\u8fbd\u5b81\u7701", "\u5929\u6d25\u5e02", "\u6cb3\u5317\u7701", "\u5c71\u4e1c\u7701", "\u6c5f\u82cf\u7701", "\u4e0a\u6d77\u5e02", "\u6d59\u6c5f\u7701", "\u798f\u5efa\u7701", "\u5e7f\u4e1c\u7701", "\u5e7f\u897f\u58ee\u65cf\u81ea\u6cbb\u533a", "\u6d77\u5357\u7701", "\u9999\u6e2f\u7279\u522b\u884c\u653f\u533a", "\u6fb3\u95e8\u7279\u522b\u884c\u653f\u533a", "\u53f0\u6e7e\u7701"},
}

NORTH_PROVINCES = {
    "\u5317\u4eac\u5e02", "\u5929\u6d25\u5e02", "\u6cb3\u5317\u7701", "\u5c71\u897f\u7701", "\u5185\u8499\u53e4\u81ea\u6cbb\u533a", "\u8fbd\u5b81\u7701", "\u5409\u6797\u7701",
    "\u9ed1\u9f99\u6c5f\u7701", "\u5c71\u4e1c\u7701", "\u6cb3\u5357\u7701", "\u9655\u897f\u7701", "\u7518\u8083\u7701", "\u5b81\u590f\u56de\u65cf\u81ea\u6cbb\u533a", "\u65b0\u7586\u7ef4\u543e\u5c14\u81ea\u6cbb\u533a",
}
SOUTH_PROVINCES = {
    "\u6d59\u6c5f\u7701", "\u798f\u5efa\u7701", "\u6c5f\u897f\u7701", "\u6e56\u5357\u7701", "\u5e7f\u4e1c\u7701", "\u5e7f\u897f\u58ee\u65cf\u81ea\u6cbb\u533a", "\u6d77\u5357\u7701",
    "\u8d35\u5dde\u7701", "\u4e91\u5357\u7701", "\u9999\u6e2f\u7279\u522b\u884c\u653f\u533a", "\u6fb3\u95e8\u7279\u522b\u884c\u653f\u533a", "\u53f0\u6e7e\u7701",
}

# City-level entries resolve destinations in provinces crossed by, bordering,
# or sourced by the Yangtze.  Values describe the city centre / named station,
# not every administrative-area point.
YANGTZE_CITY_SIDE = {
    "\u5357\u4eac": "south_of_yangtze", "\u82cf\u5dde": "south_of_yangtze", "\u65e0\u9521": "south_of_yangtze",
    "\u5e38\u5dde": "south_of_yangtze", "\u5357\u901a": "north_of_yangtze", "\u5f90\u5dde": "north_of_yangtze",
    "\u5408\u80a5": "north_of_yangtze", "\u868c\u57e0": "north_of_yangtze", "\u829c\u6e56": "south_of_yangtze",
    "\u9a6c\u978d\u5c71": "south_of_yangtze", "\u6210\u90fd": "north_of_yangtze", "\u7ef5\u9633": "north_of_yangtze",
    "\u6500\u679d\u82b1": "south_of_yangtze", "\u5b9c\u5bbe": "yangtze_boundary", "\u6b66\u6c49": "yangtze_boundary",
    "\u91cd\u5e86": "yangtze_boundary", "\u5510\u5bb6\u6cb1": "yangtze_boundary", "\u4e0a\u6d77": "yangtze_boundary",
    "\u897f\u5b81": "north_of_yangtze", "\u62c9\u8428": "south_of_yangtze",
}


def geography_region_from_text(text: str) -> str | None:
    compact = "".join(str(text or "").split()).casefold()
    aliases = (
        ("north_of_yangtze", ("\u957f\u6c5f\u4ee5\u5317", "\u957f\u6c5f\u5317\u90e8", "\u6c5f\u5317\u57ce\u5e02", "\u6c5f\u5317\u5730\u533a")),
        ("south_of_yangtze", ("\u957f\u6c5f\u4ee5\u5357", "\u957f\u6c5f\u5357\u90e8", "\u6c5f\u5357\u57ce\u5e02", "\u6c5f\u5357\u5730\u533a")),
        ("yangtze_boundary", ("\u957f\u6c5f\u6cbf\u7ebf", "\u8de8\u6c5f\u57ce\u5e02", "\u957f\u6c5f\u4e24\u5cb8")),
        ("north_china", ("\u534e\u5317",)), ("northeast", ("\u4e1c\u5317",)),
        ("east_china", ("\u534e\u4e1c",)), ("central_china", ("\u534e\u4e2d",)),
        ("south_china", ("\u534e\u5357",)), ("southwest", ("\u897f\u5357",)),
        ("northwest", ("\u897f\u5317",)), ("coastal", ("\u6cbf\u6d77", "\u6d77\u5cb8\u7701\u4efd")),
    )
    return next((key for key, values in aliases if any(value in compact for value in values)), None)


def classify_row(row: Mapping[str, Any], region: str) -> bool | None:
    province = str(row.get("province") or "").strip()
    destination = "".join(str(row.get("destination") or "").split())
    if region in REGION_PROVINCES:
        return province in REGION_PROVINCES[region] if province else None
    city_side = next((side for alias, side in sorted(YANGTZE_CITY_SIDE.items(), key=lambda item: len(item[0]), reverse=True) if alias in destination), None)
    if region == "yangtze_boundary":
        return city_side == "yangtze_boundary" if city_side else None
    if region not in {"north_of_yangtze", "south_of_yangtze"}:
        return None
    if city_side:
        return city_side == region
    if province in NORTH_PROVINCES:
        return region == "north_of_yangtze"
    if province in SOUTH_PROVINCES:
        return region == "south_of_yangtze"
    return None
