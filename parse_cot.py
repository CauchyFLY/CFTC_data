from __future__ import annotations

import re
from datetime import datetime
from typing import Any

import pandas as pd


def _normalize_key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")


def _normalized_row(row: dict[str, Any]) -> dict[str, Any]:
    return {_normalize_key(key): value for key, value in row.items()}


def _pick_alias(normalized: dict[str, Any], aliases: tuple[str, ...]) -> Any:
    for alias in aliases:
        value = normalized.get(alias)
        if value not in (None, ""):
            return value
    return None


def _pick_by_tokens(
    normalized: dict[str, Any],
    token_groups: tuple[tuple[str, ...], ...],
) -> Any:
    for key, value in normalized.items():
        if value in (None, ""):
            continue
        if all(any(token in key for token in group) for group in token_groups):
            return value
    return None


STRING_FIELDS: dict[str, tuple[str, ...]] = {
    "report_date": (
        "report_date_as_yyyy_mm_dd",
        "report_date",
        "as_of_date_in_form_yyyymmdd",
    ),
    "market_name": (
        "market_and_exchange_names",
        "market_and_exchange_name",
        "market_name",
    ),
    "cftc_contract_market_code": (
        "cftc_contract_market_code",
        "contract_market_code",
        "market_code",
    ),
    "commodity_code": (
        "commodity_code",
        "cftc_commodity_code",
    ),
    "commodity_name": (
        "commodity_name",
        "commodity",
    ),
    "commodity_group": (
        "commodity_group_name",
        "commodity_group",
    ),
    "commodity_subgroup": (
        "commodity_subgroup_name",
        "commodity_subgroup",
        "subgroup",
    ),
    "contract_units": (
        "contract_units",
        "contract_unit",
    ),
}

INT_FIELDS: dict[str, tuple[str, ...]] = {
    "open_interest": ("open_interest_all", "open_interest"),
    "producer_long": (
        "producer_merchant_positions_long_all",
        "prod_merc_positions_long_all",
    ),
    "producer_short": (
        "producer_merchant_positions_short_all",
        "prod_merc_positions_short_all",
    ),
    "swap_long": ("swap_positions_long_all",),
    "swap_short": ("swap_positions_short_all",),
    "swap_spread": ("swap_positions_spread_all",),
    "managed_money_long": (
        "m_money_positions_long_all",
        "managed_money_positions_long_all",
    ),
    "managed_money_short": (
        "m_money_positions_short_all",
        "managed_money_positions_short_all",
    ),
    "managed_money_spread": (
        "m_money_positions_spread_all",
        "managed_money_positions_spread_all",
    ),
    "other_long": ("other_reportables_positions_long_all",),
    "other_short": ("other_reportables_positions_short_all",),
    "other_spread": ("other_reportables_positions_spread_all",),
    "reportable_long": ("reportable_positions_long_all",),
    "reportable_short": ("reportable_positions_short_all",),
    "nonreportable_long": ("nonreportable_positions_long_all",),
    "nonreportable_short": ("nonreportable_positions_short_all",),
    "traders_total": ("traders_total_all", "traders_total"),
    "managed_money_traders_long": (
        "m_money_traders_long_all",
        "managed_money_traders_long_all",
    ),
    "managed_money_traders_short": (
        "m_money_traders_short_all",
        "managed_money_traders_short_all",
    ),
    "managed_money_traders_spread": (
        "m_money_traders_spread_all",
        "managed_money_traders_spread_all",
    ),
}

PCT_FIELDS: dict[str, tuple[str, ...]] = {
    "gross_top4_long_pct": (
        "gross_top_4_long_pct",
        "gross_position_concentration_long_all_4_tdr",
    ),
    "gross_top4_short_pct": (
        "gross_top_4_short_pct",
        "gross_position_concentration_short_all_4_tdr",
    ),
    "gross_top8_long_pct": (
        "gross_top_8_long_pct",
        "gross_position_concentration_long_all_8_tdr",
    ),
    "gross_top8_short_pct": (
        "gross_top_8_short_pct",
        "gross_position_concentration_short_all_8_tdr",
    ),
    "net_top4_long_pct": (
        "net_top_4_long_pct",
        "net_position_concentration_long_all_4_tdr",
    ),
    "net_top4_short_pct": (
        "net_top_4_short_pct",
        "net_position_concentration_short_all_4_tdr",
    ),
    "net_top8_long_pct": (
        "net_top_8_long_pct",
        "net_position_concentration_long_all_8_tdr",
    ),
    "net_top8_short_pct": (
        "net_top_8_short_pct",
        "net_position_concentration_short_all_8_tdr",
    ),
}

TOKEN_FALLBACKS: dict[str, tuple[tuple[str, ...], ...]] = {
    "open_interest": (("open",), ("interest",)),
    "producer_long": (("producer", "prod_merc"), ("positions",), ("long",), ("all",)),
    "producer_short": (("producer", "prod_merc"), ("positions",), ("short",), ("all",)),
    "swap_long": (("swap",), ("positions",), ("long",), ("all",)),
    "swap_short": (("swap",), ("positions",), ("short",), ("all",)),
    "swap_spread": (("swap",), ("positions",), ("spread",), ("all",)),
    "managed_money_long": (("m_money", "managed_money"), ("positions",), ("long",), ("all",)),
    "managed_money_short": (("m_money", "managed_money"), ("positions",), ("short",), ("all",)),
    "managed_money_spread": (("m_money", "managed_money"), ("positions",), ("spread",), ("all",)),
    "other_long": (("other_reportables", "other"), ("positions",), ("long",), ("all",)),
    "other_short": (("other_reportables", "other"), ("positions",), ("short",), ("all",)),
    "other_spread": (("other_reportables", "other"), ("positions",), ("spread",), ("all",)),
    "reportable_long": (("reportable",), ("positions",), ("long",), ("all",)),
    "reportable_short": (("reportable",), ("positions",), ("short",), ("all",)),
    "nonreportable_long": (("nonreportable",), ("positions",), ("long",), ("all",)),
    "nonreportable_short": (("nonreportable",), ("positions",), ("short",), ("all",)),
    "gross_top4_long_pct": (("gross",), ("top", "concentration"), ("4",), ("long",)),
    "gross_top4_short_pct": (("gross",), ("top", "concentration"), ("4",), ("short",)),
    "gross_top8_long_pct": (("gross",), ("top", "concentration"), ("8",), ("long",)),
    "gross_top8_short_pct": (("gross",), ("top", "concentration"), ("8",), ("short",)),
    "net_top4_long_pct": (("net",), ("top", "concentration"), ("4",), ("long",)),
    "net_top4_short_pct": (("net",), ("top", "concentration"), ("4",), ("short",)),
    "net_top8_long_pct": (("net",), ("top", "concentration"), ("8",), ("long",)),
    "net_top8_short_pct": (("net",), ("top", "concentration"), ("8",), ("short",)),
}


def _to_int(value: Any) -> int | None:
    if value in (None, ""):
        return None
    if isinstance(value, str):
        text = value.strip().replace(",", "")
        if text in {"", "N/A", "NA", "null", "NULL", "."}:
            return None
        if text.startswith("(") and text.endswith(")"):
            text = f"-{text[1:-1]}"
        return int(float(text))
    if isinstance(value, (int, float)):
        return int(value)
    return None


def _to_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    if isinstance(value, str):
        text = value.strip().replace(",", "")
        if text in {"", "N/A", "NA", "null", "NULL", "."}:
            return None
        if text.endswith("%"):
            text = text[:-1]
        if text.startswith("(") and text.endswith(")"):
            text = f"-{text[1:-1]}"
        return float(text)
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _parse_date(value: Any) -> str | None:
    if value in (None, ""):
        return None
    if isinstance(value, str):
        text = value.strip()
        if text.endswith("T00:00:00.000"):
            text = text[:10]
        if len(text) == 8 and text.isdigit():
            return datetime.strptime(text, "%Y%m%d").date().isoformat()
        try:
            return datetime.fromisoformat(text.replace("Z", "+00:00")).date().isoformat()
        except ValueError:
            pass
    parsed = pd.to_datetime(value, errors="coerce")
    if pd.isna(parsed):
        return None
    return parsed.date().isoformat()


def _normalize_report_type(value: Any) -> str:
    text = str(value or "").strip().upper().replace(" ", "_")
    aliases = {
        "FUTURES_ONLY": "FUTURES_ONLY",
        "FUTURESONLY": "FUTURES_ONLY",
        "FUT_ONLY": "FUTURES_ONLY",
        "COMBINED": "COMBINED",
        "FUTURES_AND_OPTIONS_COMBINED": "COMBINED",
        "COMBINED_FUTURES_AND_OPTIONS": "COMBINED",
    }
    return aliases.get(text, text or "UNKNOWN")


def _extract_field(normalized: dict[str, Any], field_name: str, aliases: tuple[str, ...]) -> Any:
    value = _pick_alias(normalized, aliases)
    if value not in (None, ""):
        return value
    fallback = TOKEN_FALLBACKS.get(field_name)
    if fallback is None:
        return None
    return _pick_by_tokens(normalized, fallback)


def build_standard_row(row: dict[str, Any], report_type: str | None = None) -> dict[str, Any]:
    normalized = _normalized_row(row)
    standard: dict[str, Any] = {}

    for field_name, aliases in STRING_FIELDS.items():
        standard[field_name] = _extract_field(normalized, field_name, aliases)

    for field_name, aliases in INT_FIELDS.items():
        standard[field_name] = _to_int(_extract_field(normalized, field_name, aliases))

    for field_name, aliases in PCT_FIELDS.items():
        standard[field_name] = _to_float(_extract_field(normalized, field_name, aliases))

    standard["report_date"] = _parse_date(standard.get("report_date"))
    standard["report_type"] = _normalize_report_type(report_type)

    producer_long = standard.get("producer_long")
    producer_short = standard.get("producer_short")
    standard["producer_net"] = (
        producer_long - producer_short if producer_long is not None and producer_short is not None else None
    )

    swap_long = standard.get("swap_long")
    swap_short = standard.get("swap_short")
    standard["swap_net"] = (
        swap_long - swap_short if swap_long is not None and swap_short is not None else None
    )

    managed_money_long = standard.get("managed_money_long")
    managed_money_short = standard.get("managed_money_short")
    standard["managed_money_net"] = (
        managed_money_long - managed_money_short
        if managed_money_long is not None and managed_money_short is not None
        else None
    )

    other_long = standard.get("other_long")
    other_short = standard.get("other_short")
    standard["other_net"] = (
        other_long - other_short if other_long is not None and other_short is not None else None
    )

    open_interest = standard.get("open_interest")
    if open_interest not in (None, 0):
        for metric_name, numerator_name in (
            ("managed_money_net_pct_oi", "managed_money_net"),
            ("producer_net_pct_oi", "producer_net"),
            ("swap_net_pct_oi", "swap_net"),
        ):
            numerator = standard.get(numerator_name)
            standard[metric_name] = round(numerator / open_interest, 4) if numerator is not None else None
    else:
        standard["managed_money_net_pct_oi"] = None
        standard["producer_net_pct_oi"] = None
        standard["swap_net_pct_oi"] = None

    return {key: value for key, value in standard.items() if value is not None}


def rows_to_dataframe(rows: list[dict[str, Any]], *, report_type: str) -> pd.DataFrame:
    cleaned_rows = [build_standard_row(row, report_type=report_type) for row in rows]
    data_frame = pd.DataFrame(cleaned_rows)
    if data_frame.empty:
        return data_frame
    return data_frame
