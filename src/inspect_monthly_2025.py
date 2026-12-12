"""
Investigate monthly EU imports of Indian HS 7208 steel products.

Purpose:
- Retrieve monthly 2025 import values.
- Retrieve monthly 2025 net mass.
- Decode Eurostat JSON-stat observations.
- Compare monthly totals with annual 2025 observations.
"""

import json
import logging
from pathlib import Path

import pandas as pd
import requests

# --------------------------------------------------
# 1. Project configuration
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"

API_URL = "https://ec.europa.eu/eurostat/api/comext/dissemination/statistics/1.0/data/DS-045409"

COMMON_PARAMS = {
    "format": "JSON",
    "lang": "EN",
    "freq": "M",
    "reporter": "EU27_2020",
    "partner": "IN",
    "product": "7208",
    "flow": "1",
    "sinceTimePeriod": "2025-01",
    "untilTimePeriod": "2025-12",
}

INDICATORS = {
    "import_value_eur": "VALUE_IN_EUROS",
    "quantity_100kg": "QUANTITY_IN_100KG",
}

EXPECTED_MONTHS = {f"2025-{month:02d}" for month in range(1, 13)}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# --------------------------------------------------
# 2. JSON-stat helpers
# --------------------------------------------------


def get_vector_value(vector, position):
    """Retrieve a JSON-stat observation or status."""

    if isinstance(vector, dict):
        return vector.get(str(position))

    if isinstance(vector, list) and position < len(vector):
        return vector[position]

    return None


def decode_json_stat(payload):
    """Decode time-indexed observations from Eurostat JSON-stat."""

    time_index = payload["dimension"]["time"]["category"]["index"]

    if isinstance(time_index, dict):
        periods = sorted(
            time_index.items(),
            key=lambda item: item[1],
        )
    elif isinstance(time_index, list):
        periods = [(period, position) for position, period in enumerate(time_index)]
    else:
        raise TypeError("Unsupported JSON-stat time index.")

    values = payload.get("value", {})
    statuses = payload.get("status", {})

    observations = {}

    for period, position in periods:
        observations[str(period)] = {
            "value": get_vector_value(values, position),
            "status": get_vector_value(statuses, position),
        }

    return observations


# --------------------------------------------------
# 3. Retrieve monthly Eurostat data
# --------------------------------------------------


def fetch_indicator(indicator):
    """Retrieve one monthly indicator from Eurostat."""

    params = {
        **COMMON_PARAMS,
        "indicators": indicator,
    }

    logger.info("Requesting indicator: %s", indicator)

    response = requests.get(
        API_URL,
        params=params,
        timeout=90,
    )

    logger.info("HTTP status: %s", response.status_code)

    response.raise_for_status()

    payload = response.json()

    if payload.get("error"):
        raise RuntimeError(f"Eurostat returned an error: {payload['error']}")

    filename = f"eurostat_eu27_india_7208_{indicator.lower()}_monthly_2025.json"

    RAW_DIR.mkdir(parents=True, exist_ok=True)

    output_path = RAW_DIR / filename

    with output_path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2)

    logger.info("Raw response saved: %s", output_path)

    return payload


# --------------------------------------------------
# 4. Compare annual and monthly observations
# --------------------------------------------------


def get_annual_observation(filename):
    """Retrieve the 2025 observation from an existing annual file."""

    path = RAW_DIR / filename

    if not path.exists():
        raise FileNotFoundError(path)

    with path.open("r", encoding="utf-8") as file:
        payload = json.load(file)

    observations = decode_json_stat(payload)

    return observations.get("2025", {})


def compare_with_annual(
    monthly_total,
    annual_filename,
    label,
):
    """Compare the monthly sum against the annual observation."""

    annual = get_annual_observation(annual_filename)

    annual_value = annual.get("value")

    print(f"\n{label} RECONCILIATION")
    print("=" * 50)

    print("Monthly sum:", monthly_total)
    print("Annual observation:", annual_value)

    if annual_value is None or monthly_total is None:
        print("Comparison unavailable due to missing observations.")
        return

    difference = monthly_total - float(annual_value)

    difference_pct = difference / float(annual_value) * 100 if float(annual_value) != 0 else None

    print("Difference:", difference)
    print("Difference percentage:", difference_pct)


# --------------------------------------------------
# 5. Build monthly analytical dataset
# --------------------------------------------------


def prepare_monthly_dataset():

    payloads = {}

    for column, indicator in INDICATORS.items():
        payloads[column] = fetch_indicator(indicator)

    value_data = decode_json_stat(payloads["import_value_eur"])

    quantity_data = decode_json_stat(payloads["quantity_100kg"])

    value_periods = set(value_data)
    quantity_periods = set(quantity_data)

    if value_periods != quantity_periods:
        raise ValueError("Value and quantity datasets have different months.")

    missing_months = sorted(EXPECTED_MONTHS - value_periods)

    if missing_months:
        logger.warning(
            "Months absent from the response: %s",
            missing_months,
        )

    rows = []

    for month in sorted(value_periods):
        import_value = value_data[month]["value"]
        quantity = quantity_data[month]["value"]

        import_value = float(import_value) if import_value is not None else None

        quantity = float(quantity) if quantity is not None else None

        net_mass = quantity * 0.1 if quantity is not None else None

        unit_value = (
            import_value / net_mass
            if (import_value is not None and net_mass is not None and net_mass > 0)
            else None
        )

        rows.append(
            {
                "month": month,
                "reporter": "EU27_2020",
                "partner": "IN",
                "product_code": "7208",
                "flow": "IMPORT",
                "import_value_eur": import_value,
                "quantity_100kg": quantity,
                "net_mass_tonnes": net_mass,
                "indicative_unit_value_eur_per_tonne": unit_value,
                "value_status": value_data[month]["status"],
                "quantity_status": quantity_data[month]["status"],
            }
        )

    df = pd.DataFrame(rows)

    if df["month"].duplicated().any():
        raise ValueError("Duplicate monthly observations detected.")

    return df


# --------------------------------------------------
# 6. Main execution
# --------------------------------------------------


def main():

    df = prepare_monthly_dataset()

    PROCESSED_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = PROCESSED_DIR / "eurostat_eu27_india_7208_monthly_2025.csv"

    df.to_csv(
        output_path,
        index=False,
    )

    print("\nMONTHLY TRADE OBSERVATIONS")
    print("=" * 75)
    print(df.to_string(index=False))

    value_total = df["import_value_eur"].sum(min_count=1)
    quantity_total = df["quantity_100kg"].sum(min_count=1)

    print("\nMONTHLY COVERAGE")
    print("Months in response:", len(df))
    print("Months with import values:", df["import_value_eur"].notna().sum())
    print("Months with quantities:", df["quantity_100kg"].notna().sum())

    print("\nMONTHLY AGGREGATES")
    print("Import value EUR:", value_total)
    print("Quantity in 100 kg:", quantity_total)

    if pd.notna(quantity_total):
        print("Net mass tonnes:", quantity_total * 0.1)

    compare_with_annual(
        value_total,
        "eurostat_eu27_india_7208_value_2022_2025.json",
        "IMPORT VALUE",
    )

    compare_with_annual(
        quantity_total,
        "eurostat_eu27_india_7208_quantity_2022_2025.json",
        "NET MASS",
    )

    print("\nProcessed file:", output_path)

    logger.info("Monthly investigation completed.")


if __name__ == "__main__":
    main()
