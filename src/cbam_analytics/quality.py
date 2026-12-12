from __future__ import annotations

import pandas as pd


def partition_trade_for_exposure(
    trade: pd.DataFrame,
    partner_code: str = "IN",
    flow_code: str = "IMPORT",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Separate CBAM-exposure-eligible trade rows from rows needing review.

    The excluded file retains original observations and an exclusion_reason.
    Missing quantity is not imputed as zero; a positive value with zero mass is
    quarantined because it would otherwise generate a false zero-emissions row.
    """
    required = {
        "reference_year",
        "reporter_code",
        "partner_code",
        "flow_code",
        "cn_code",
        "cn_version_year",
        "trade_value_eur",
        "quantity_100kg",
    }
    missing = required - set(trade.columns)
    if missing:
        raise ValueError(f"Trade input missing required columns: {sorted(missing)}")

    frame = trade.copy()
    frame["partner_code"] = frame["partner_code"].astype(str)
    frame["flow_code"] = frame["flow_code"].astype(str).str.upper()
    frame = frame[
        (frame.partner_code == str(partner_code)) & (frame.flow_code == str(flow_code).upper())
    ].copy()
    if frame.empty:
        raise ValueError("No trade rows match the configured India/import filter")

    value = pd.to_numeric(frame["trade_value_eur"], errors="coerce")
    quantity = pd.to_numeric(frame["quantity_100kg"], errors="coerce")
    cn = frame["cn_code"].astype(str).str.replace(" ", "", regex=False)
    version = pd.to_numeric(frame["cn_version_year"], errors="coerce")

    reasons = []
    for i in range(len(frame)):
        row_reasons = []
        if pd.isna(value.iloc[i]):
            row_reasons.append("trade_value_missing_or_non_numeric")
        elif value.iloc[i] < 0:
            row_reasons.append("negative_trade_value")
        if pd.isna(quantity.iloc[i]):
            row_reasons.append("quantity_missing_or_non_numeric")
        elif quantity.iloc[i] < 0:
            row_reasons.append("negative_quantity")
        elif quantity.iloc[i] == 0 and value.iloc[i] > 0:
            row_reasons.append("positive_value_with_zero_quantity")
        if len(cn.iloc[i]) != 8 or not cn.iloc[i].isdigit():
            row_reasons.append("invalid_cn8_code")
        if pd.isna(version.iloc[i]):
            row_reasons.append("cn_version_year_missing")
        reasons.append(";".join(row_reasons))

    frame["exclusion_reason"] = reasons
    eligible = frame[frame.exclusion_reason.eq("")].drop(columns=["exclusion_reason"]).copy()
    excluded = frame[~frame.exclusion_reason.eq("")].copy()
    eligible["trade_value_eur"] = value.loc[eligible.index].astype(float)
    eligible["quantity_100kg"] = quantity.loc[eligible.index].astype(float)
    eligible["cn_code"] = cn.loc[eligible.index]
    return eligible.reset_index(drop=True), excluded.reset_index(drop=True)
