import pandas as pd

from Agents.data_repair_service import analyse_repairs, apply_confirmed_repairs


def source_dataframe() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "\u6750\u6599\u53f7": " P-001 ",
                "\u539a\u5ea6": 1.2,
                "\u5bbd\u5ea6": 1000.0,
                "\u5916\u5f84": 1500.0,
                "\u6bdb\u91cd": 20.0,
                "\u51c0\u91cd": 19.8,
                "\u5230\u7ad9": "Sydny",
                "\u6536\u8d27\u5355\u4f4d": None,
                "\u5907\u6ce8": "  Priority   delivery  ",
            }
        ]
    )


def mapping() -> dict[str, str]:
    return {
        "material_no": "\u6750\u6599\u53f7",
        "thickness": "\u539a\u5ea6",
        "width": "\u5bbd\u5ea6",
        "outer_diameter": "\u5916\u5f84",
        "gross_weight_tonne": "\u6bdb\u91cd",
        "net_weight_tonne": "\u51c0\u91cd",
        "destination": "\u5230\u7ad9",
        "receiver": "\u6536\u8d27\u5355\u4f4d",
        "remarks": "\u5907\u6ce8",
    }


def test_exact_material_master_data_can_fill_and_correct_with_confirmation() -> None:
    source = source_dataframe()
    original = source.copy(deep=True)
    master = pd.DataFrame(
        [
            {
                "material_no": "P-001",
                "destination": "Sydney",
                "receiver": "BAJC Sydney DC",
            }
        ]
    )

    analysis = analyse_repairs(
        source,
        mapping(),
        master_dataframe=master,
        master_source_name="approved_master.xlsx",
    )

    by_field = {item["field"]: item for item in analysis.suggestions}
    assert by_field["destination"]["repair_type"] == "authoritative_correction"
    assert by_field["destination"]["changes_loading_input"] is True
    assert by_field["receiver"]["repair_type"] == "authoritative_fill"
    assert by_field["remarks"]["repair_type"] == "deterministic_format_repair"

    selected = [
        by_field["destination"]["repair_id"],
        by_field["receiver"]["repair_id"],
        by_field["remarks"]["repair_id"],
    ]
    repaired, repaired_mapping, changes = apply_confirmed_repairs(
        source, mapping(), analysis.suggestions, selected
    )

    assert source.equals(original)
    assert repaired.iloc[0][repaired_mapping["destination"]] == "Sydney"
    assert repaired.iloc[0][repaired_mapping["receiver"]] == "BAJC Sydney DC"
    assert repaired.iloc[0][repaired_mapping["remarks"]] == "Priority delivery"
    assert len(changes) == 3


def test_missing_fact_without_master_evidence_remains_unresolved() -> None:
    analysis = analyse_repairs(source_dataframe(), mapping())

    unresolved_fields = {item["field"] for item in analysis.unresolved}
    assert "receiver" in unresolved_fields
    assert not any(
        item["field"] == "receiver" for item in analysis.suggestions
    )


def test_duplicate_master_material_is_not_used_as_authority() -> None:
    master = pd.DataFrame(
        [
            {"material_no": "P-001", "destination": "Sydney"},
            {"material_no": "P-001", "destination": "Melbourne"},
        ]
    )

    analysis = analyse_repairs(
        source_dataframe(), mapping(), master_dataframe=master
    )

    assert analysis.duplicate_master_materials == ["P-001"]
    assert not any(
        item["repair_type"].startswith("authoritative")
        for item in analysis.suggestions
    )
