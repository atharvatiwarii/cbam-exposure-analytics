from __future__ import annotations

import re

import pandas as pd


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_")


def generate_scenario_grid(
    base_price: float,
    model_year: int = 2026,
    production_routes: list[str] | None = None,
    route_source_references: dict[str, str] | None = None,
    regulatory_reference_date: str = "2026-12-12",
    model_version: str = "1.0.0",
) -> pd.DataFrame:
    """Create low/central/high price/emissions sensitivities for supplied routes.

    Routes are not invented by this function. Callers must source them from
    validated origin- and product-applicable regulatory defaults or from a
    documented, verified actual-production dataset. Multipliers are analyst
    assumptions, not official forecasts.
    """
    if base_price <= 0:
        raise ValueError("base_price must be positive")

    try:
        pd.Timestamp(regulatory_reference_date)
    except Exception as exc:
        raise ValueError(
            "regulatory_reference_date must be a valid ISO date"
        ) from exc

    if not model_version.strip():
        raise ValueError("model_version must be non-empty")

    if not production_routes:
        raise ValueError("Supply at least one route from validated source data")

    routes = sorted(
        {str(r).strip() for r in production_routes if str(r).strip()}
    )

    if not routes:
        raise ValueError("No usable production routes were supplied")

    route_refs = route_source_references or {}

    bands = [
        ("low", 0.90, 0.80),
        ("central", 1.00, 1.00),
        ("high", 1.10, 1.20),
    ]

    rows = []

    for route in routes:
        route_ref = route_refs.get(route, "")

        if not route_ref.strip():
            raise ValueError(
                f"Missing source reference for production route: {route}"
            )

        for name, emissions_mult, price_mult in bands:
            rows.append(
                {
                    "scenario_id": f"{model_year}_{_slug(route)}_{name}",
                    "scenario_name": f"{route} - {name.title()}",
                    "model_year": int(model_year),
                    "regulatory_reference_date": str(regulatory_reference_date),
                    "model_version": model_version,
                    "production_route": route,
                    "production_route_source_reference": route_ref,
                    "emissions_multiplier": emissions_mult,
                    "price_multiplier": price_mult,
                    "base_certificate_price_eur_per_tco2e": float(base_price),
                    "price_anchor_reference": (
                        "Pending explicit price-period/source reference"
                    ),
                    "description": (
                        f"Illustrative {name} sensitivity for the "
                        f"source-supported route {route}; "
                        "multipliers are analyst assumptions, not forecasts "
                        "or official values."
                    ),
                }
            )

    return pd.DataFrame(rows)