"""
Prepare Eurostat Comext JSON-stat observations.

Combines:
- Import value in EUR
- Quantity in 100 kg

Initial scope:
EU27_2020 -> India
HS 7208
Annual observations, 2022-2025
"""

import json
import logging
from datetime import UTC, datetime
from math import isfinite
from pathlib import Path
from typing import Any

import pandas as pd

# --------------------------------------------------
# 1. Project configuration
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

VALUE_FILE = "eurostat_eu27_india_7208_value_2022_2025.json"

QUANTITY_FILE = "eurostat_eu27_india_7208_quantity_2022_2025.json"

EXPECTED_YEARS = {"2022", "2023", "2024", "2025"}

EXPECTED_SCOPE = {
    "freq": "A",
    "reporter": "EU27_2020",
    "partner": "IN",
    "product": "7208",
    "flow": "1",
}

# --------------------------------------------------
# 2. Logging configuration
# --------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# 3. Load JSON data
# --------------------------------------------------


def load_json(path: Path) -> dict[str, Any]:
    """Load a Eurostat JSON-stat response."""

    if not path.exists():
        raise FileNotFoundError(f"Missing file: {path}")

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


# --------------------------------------------------
# 4. Decode JSON-stat observations
# --------------------------------------------------


def get_vector_value(
    vector: dict[str, Any] | list[Any],
    position: int,
) -> Any:
    """Retrieve a value or status using its position."""

    if isinstance(vector, dict):
        return vector.get(str(position))

    if isinstance(vector, list) and position < len(vector):
        return vector[position]

    return None


def get_dimension_code(
    payload: dict[str, Any],
    dimension_name: str,
) -> str:
    """Return the single selected category of a dimension."""

    try:
        index = payload["dimension"][dimension_name]["category"]["index"]
    except KeyError as exc:
        raise ValueError(f"Missing dimension: {dimension_name}") from exc

    if isinstance(index, dict) and len(index) == 1:
        return str(next(iter(index)))

    if isinstance(index, list) and len(index) == 1:
        return str(index[0])

    raise ValueError(f"Expected one selected value for {dimension_name}; received {index}")


def decode_time_series(
    payload: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Decode Eurostat observations into year-value pairs."""

    dimension = payload.get("dimension", {}).get("time")

    if dimension is None:
        raise ValueError("Time dimension missing from response.")

    time_index = dimension["category"]["index"]

    if isinstance(time_index, dict):
        periods = sorted(
            time_index.items(),
            key=lambda item: item[1],
        )

    elif isinstance(time_index, list):
        periods = [(period, position) for position, period in enumerate(time_index)]

    else:
        raise TypeError("Unsupported time dimension format. Expected a dictionary or list.")

    values = payload.get("value", {})
    statuses = payload.get("status", {})

    observations = {}

    for year, position in periods:
        observations[str(year)] = {
            "value": get_vector_value(values, position),
            "status": get_vector_value(statuses, position),
        }

    return observations


# --------------------------------------------------
# 5. Validate dataset scope
# --------------------------------------------------


def validate_scope(
    value_payload: dict[str, Any],
    quantity_payload: dict[str, Any],
) -> None:
    """Verify that both indicator responses describe the same trade."""

    for dimension, expected_code in EXPECTED_SCOPE.items():
        value_code = get_dimension_code(
            value_payload,
            dimension,
        )

        quantity_code = get_dimension_code(
            quantity_payload,
            dimension,
        )

        if value_code != expected_code:
            raise ValueError(f"Unexpected {dimension} in value data: {value_code}")

        if quantity_code != expected_code:
            raise ValueError(f"Unexpected {dimension} in quantity data: {quantity_code}")

    value_indicator = get_dimension_code(
        value_payload,
        "indicators",
    )

    quantity_indicator = get_dimension_code(
        quantity_payload,
        "indicators",
    )

    if value_indicator != "VALUE_IN_EUROS":
        raise ValueError(f"Unexpected value indicator: {value_indicator}")

    if quantity_indicator != "QUANTITY_IN_100KG":
        raise ValueError(f"Unexpected quantity indicator: {quantity_indicator}")


# --------------------------------------------------
# 6. Prepare analytical dataset
# --------------------------------------------------


def prepare_dataset() -> pd.DataFrame:
    """Combine value and quantity observations."""

    logger.info("Loading Eurostat source files.")

    value_payload = load_json(RAW_DIR / VALUE_FILE)

    quantity_payload = load_json(RAW_DIR / QUANTITY_FILE)

    logger.info("Validating dataset scope.")

    validate_scope(
        value_payload,
        quantity_payload,
    )

    value_data = decode_time_series(value_payload)
    quantity_data = decode_time_series(quantity_payload)

    value_years = set(value_data)
    quantity_years = set(quantity_data)

    if value_years != quantity_years:
        raise ValueError("Value and quantity datasets have different years.")

    if value_years != EXPECTED_YEARS:
        raise ValueError(f"Unexpected reporting years: {value_years}")

    logger.info("Combining annual observations.")

    rows = []

    for year in sorted(EXPECTED_YEARS):
        import_value = value_data[year]["value"]
        quantity_100kg = quantity_data[year]["value"]

        if import_value is None or quantity_100kg is None:
            raise ValueError(f"Missing value or quantity for {year}.")

        import_value = float(import_value)
        quantity_100kg = float(quantity_100kg)

        if not isfinite(import_value) or not isfinite(quantity_100kg):
            raise ValueError(f"Non-finite trade observation for {year}.")

        if import_value < 0 or quantity_100kg <= 0:
            raise ValueError(f"Invalid trade observation for {year}.")

        # Eurostat quantity unit: 100 kilograms.
        net_mass_tonnes = quantity_100kg * 0.1

        # Indicative customs unit value, not a market price.
        unit_value = import_value / net_mass_tonnes

        rows.append(
            {
                "year": int(year),
                "reporter": "EU27_2020",
                "partner": "IN",
                "product_code": "7208",
                "flow": "IMPORT",
                "import_value_eur": import_value,
                "quantity_100kg": quantity_100kg,
                "net_mass_tonnes": net_mass_tonnes,
                "indicative_unit_value_eur_per_tonne": unit_value,
                "value_status": value_data[year]["status"],
                "quantity_status": quantity_data[year]["status"],
                "value_dataset_updated": value_payload.get("updated"),
                "quantity_dataset_updated": quantity_payload.get("updated"),
            }
        )

    df = pd.DataFrame(rows)

    # Final integrity checks.
    if df["year"].duplicated().any():
        raise ValueError("Duplicate annual observations detected.")

    if df["import_value_eur"].isna().any():
        raise ValueError("Missing import values detected.")

    if df["net_mass_tonnes"].isna().any():
        raise ValueError("Missing net mass detected.")

    logger.info(
        "Dataset validation completed: %s observations.",
        len(df),
    )

    return df


# --------------------------------------------------
# 7. Save processed dataset
# --------------------------------------------------


def save_dataset(df: pd.DataFrame) -> Path:
    """Save the combined analytical dataset."""

    PROCESSED_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    df = df.copy()

    df["extraction_timestamp_utc"] = datetime.now(UTC).isoformat()

    output_path = PROCESSED_DIR / "eurostat_eu27_india_7208_annual_2022_2025.csv"

    df.to_csv(
        output_path,
        index=False,
        encoding="utf-8",
    )

    logger.info("Processed dataset saved: %s", output_path)

    return output_path


# --------------------------------------------------
# 8. Main execution
# --------------------------------------------------


def main() -> None:
    """Execute the complete preparation workflow."""

    try:
        df = prepare_dataset()

        output_path = save_dataset(df)

        print("\nFINAL ANALYTICAL DATASET")
        print("=" * 70)
        print(df.to_string(index=False))

        print("\nOUTPUT FILE")
        print(output_path)

        logger.info("Preparation completed successfully.")

    except (FileNotFoundError, ValueError, TypeError) as exc:
        logger.error("Preparation failed: %s", exc)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
