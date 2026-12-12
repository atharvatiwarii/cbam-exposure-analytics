"""Tests for Eurostat data preparation."""

import importlib.util
import json
from pathlib import Path

import pytest

# --------------------------------------------------
# Load project module
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = PROJECT_ROOT / "src" / "prepare_eurostat.py"

spec = importlib.util.spec_from_file_location(
    "prepare_eurostat",
    MODULE_PATH,
)

if spec is None or spec.loader is None:
    raise ImportError("Unable to load prepare_eurostat module.")

module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


# --------------------------------------------------
# Synthetic test data
# --------------------------------------------------

YEARS = ["2022", "2023", "2024", "2025"]


def make_payload(
    indicator: str,
    values: list[float | None],
    partner: str = "IN",
) -> dict:
    """Create a synthetic Eurostat JSON-stat response."""

    dimensions = {
        "freq": {"category": {"index": {"A": 0}}},
        "reporter": {"category": {"index": {"EU27_2020": 0}}},
        "partner": {"category": {"index": {partner: 0}}},
        "product": {"category": {"index": {"7208": 0}}},
        "flow": {"category": {"index": {"1": 0}}},
        "indicators": {"category": {"index": {indicator: 0}}},
        "time": {"category": {"index": {year: position for position, year in enumerate(YEARS)}}},
    }

    return {
        "label": "Synthetic Eurostat dataset",
        "updated": "2026-11-13T11:00:00+0100",
        "dimension": dimensions,
        "value": {str(position): value for position, value in enumerate(values)},
    }


# --------------------------------------------------
# Test 1: Time dimension decoding
# --------------------------------------------------


def test_decode_time_series():
    """Check that year positions are decoded correctly."""

    payload = make_payload(
        "VALUE_IN_EUROS",
        [1000, 2000, 3000, 4000],
    )

    result = module.decode_time_series(payload)

    assert len(result) == 4
    assert result["2022"]["value"] == 1000
    assert result["2023"]["value"] == 2000
    assert result["2025"]["value"] == 4000


# --------------------------------------------------
# Test 2: Combining value and quantity
# --------------------------------------------------


def test_prepare_dataset_combines_indicators(
    tmp_path,
    monkeypatch,
):
    """Check integration and financial calculations."""

    monkeypatch.setattr(module, "RAW_DIR", tmp_path)

    value_payload = make_payload(
        "VALUE_IN_EUROS",
        [1000, 2000, 3000, 4000],
    )

    quantity_payload = make_payload(
        "QUANTITY_IN_100KG",
        [10, 20, 30, 40],
    )

    (tmp_path / module.VALUE_FILE).write_text(
        json.dumps(value_payload),
        encoding="utf-8",
    )

    (tmp_path / module.QUANTITY_FILE).write_text(
        json.dumps(quantity_payload),
        encoding="utf-8",
    )

    df = module.prepare_dataset()

    assert len(df) == 4

    assert df["year"].tolist() == [2022, 2023, 2024, 2025]

    # 10 units of 100 kg = 1 tonne.
    assert df.loc[0, "net_mass_tonnes"] == pytest.approx(1.0)

    # EUR 1,000 / 1 tonne = EUR 1,000 per tonne.
    assert df.loc[0, "indicative_unit_value_eur_per_tonne"] == pytest.approx(1000)

    assert not df["import_value_eur"].isna().any()


# --------------------------------------------------
# Test 3: Rejecting mismatched partner
# --------------------------------------------------


def test_rejects_mismatched_partner(
    tmp_path,
    monkeypatch,
):
    """Ensure value and quantity data describe the same partner."""

    monkeypatch.setattr(module, "RAW_DIR", tmp_path)

    value_payload = make_payload(
        "VALUE_IN_EUROS",
        [1000, 2000, 3000, 4000],
        partner="IN",
    )

    quantity_payload = make_payload(
        "QUANTITY_IN_100KG",
        [10, 20, 30, 40],
        partner="FR",
    )

    (tmp_path / module.VALUE_FILE).write_text(
        json.dumps(value_payload),
        encoding="utf-8",
    )

    (tmp_path / module.QUANTITY_FILE).write_text(
        json.dumps(quantity_payload),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="partner"):
        module.prepare_dataset()


# --------------------------------------------------
# Test 4: Rejecting missing quantity
# --------------------------------------------------


def test_rejects_missing_quantity(
    tmp_path,
    monkeypatch,
):
    """Ensure missing physical quantities are not accepted."""

    monkeypatch.setattr(module, "RAW_DIR", tmp_path)

    value_payload = make_payload(
        "VALUE_IN_EUROS",
        [1000, 2000, 3000, 4000],
    )

    quantity_payload = make_payload(
        "QUANTITY_IN_100KG",
        [10, 20, None, 40],
    )

    (tmp_path / module.VALUE_FILE).write_text(
        json.dumps(value_payload),
        encoding="utf-8",
    )

    (tmp_path / module.QUANTITY_FILE).write_text(
        json.dumps(quantity_payload),
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Missing value or quantity",
    ):
        module.prepare_dataset()
