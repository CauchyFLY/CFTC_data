from __future__ import annotations

import argparse
import json
import logging
import os
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import pymysql
from pymysql.cursors import DictCursor

from cftc_data.config import load_app_config
from download_cftc import DATASET_CONFIG, download_dataset
from parse_cot import rows_to_dataframe

logger = logging.getLogger(__name__)

RAW_SQL = """
CREATE TABLE IF NOT EXISTS cot_disaggregated_raw (
    id BIGINT NOT NULL AUTO_INCREMENT,
    report_date DATE NOT NULL,
    market_name VARCHAR(255) NULL,
    cftc_contract_market_code VARCHAR(50) NULL,
    commodity_code VARCHAR(50) NULL,
    commodity_name VARCHAR(255) NULL,
    report_type VARCHAR(50) NOT NULL,
    raw_json JSON NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY idx_cot_raw_report_date (report_date),
    KEY idx_cot_raw_market_code (cftc_contract_market_code),
    KEY idx_cot_raw_report_type (report_type),
    UNIQUE KEY uq_cot_raw_report (report_date, cftc_contract_market_code, report_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

STANDARD_SQL = """
CREATE TABLE IF NOT EXISTS cot_disaggregated (
    id BIGINT NOT NULL AUTO_INCREMENT,
    report_date DATE NOT NULL,
    market_name VARCHAR(255) NULL,
    cftc_contract_market_code VARCHAR(50) NULL,
    commodity_code VARCHAR(50) NULL,
    commodity_name VARCHAR(255) NULL,
    commodity_group VARCHAR(100) NULL,
    commodity_subgroup VARCHAR(100) NULL,
    contract_units VARCHAR(100) NULL,
    report_type VARCHAR(50) NOT NULL,
    open_interest BIGINT NULL,
    producer_long BIGINT NULL,
    producer_short BIGINT NULL,
    producer_net BIGINT NULL,
    swap_long BIGINT NULL,
    swap_short BIGINT NULL,
    swap_spread BIGINT NULL,
    swap_net BIGINT NULL,
    managed_money_long BIGINT NULL,
    managed_money_short BIGINT NULL,
    managed_money_spread BIGINT NULL,
    managed_money_net BIGINT NULL,
    other_long BIGINT NULL,
    other_short BIGINT NULL,
    other_spread BIGINT NULL,
    other_net BIGINT NULL,
    reportable_long BIGINT NULL,
    reportable_short BIGINT NULL,
    nonreportable_long BIGINT NULL,
    nonreportable_short BIGINT NULL,
    managed_money_net_pct_oi DECIMAL(10,4) NULL,
    producer_net_pct_oi DECIMAL(10,4) NULL,
    swap_net_pct_oi DECIMAL(10,4) NULL,
    traders_total INT NULL,
    managed_money_traders_long INT NULL,
    managed_money_traders_short INT NULL,
    managed_money_traders_spread INT NULL,
    gross_top4_long_pct DECIMAL(10,4) NULL,
    gross_top4_short_pct DECIMAL(10,4) NULL,
    gross_top8_long_pct DECIMAL(10,4) NULL,
    gross_top8_short_pct DECIMAL(10,4) NULL,
    net_top4_long_pct DECIMAL(10,4) NULL,
    net_top4_short_pct DECIMAL(10,4) NULL,
    net_top8_long_pct DECIMAL(10,4) NULL,
    net_top8_short_pct DECIMAL(10,4) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    UNIQUE KEY uq_cot_standard_report (report_date, cftc_contract_market_code, report_type),
    KEY idx_cot_standard_report_date (report_date),
    KEY idx_cot_standard_market_code (cftc_contract_market_code),
    KEY idx_cot_standard_report_type (report_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
"""

STANDARD_COLUMNS = [
    "report_date",
    "market_name",
    "cftc_contract_market_code",
    "commodity_code",
    "commodity_name",
    "commodity_group",
    "commodity_subgroup",
    "contract_units",
    "report_type",
    "open_interest",
    "producer_long",
    "producer_short",
    "producer_net",
    "swap_long",
    "swap_short",
    "swap_spread",
    "swap_net",
    "managed_money_long",
    "managed_money_short",
    "managed_money_spread",
    "managed_money_net",
    "other_long",
    "other_short",
    "other_spread",
    "other_net",
    "reportable_long",
    "reportable_short",
    "nonreportable_long",
    "nonreportable_short",
    "managed_money_net_pct_oi",
    "producer_net_pct_oi",
    "swap_net_pct_oi",
    "traders_total",
    "managed_money_traders_long",
    "managed_money_traders_short",
    "managed_money_traders_spread",
    "gross_top4_long_pct",
    "gross_top4_short_pct",
    "gross_top8_long_pct",
    "gross_top8_short_pct",
    "net_top4_long_pct",
    "net_top4_short_pct",
    "net_top8_long_pct",
    "net_top8_short_pct",
]


def _mysql_kwargs() -> dict[str, Any]:
    load_app_config()
    mysql_host = os.environ.get("MYSQL_HOST", "127.0.0.1")
    mysql_port = int(os.environ.get("MYSQL_PORT", "3306"))
    mysql_user = os.environ.get("MYSQL_USER")
    mysql_password = os.environ.get("MYSQL_PASSWORD")
    mysql_database = os.environ.get("MYSQL_DATABASE")
    mysql_socket = os.environ.get("MYSQL_SOCKET") or None
    connect_timeout = int(os.environ.get("MYSQL_CONNECT_TIMEOUT", "10"))

    missing = [
        name
        for name, value in {
            "MYSQL_USER": mysql_user,
            "MYSQL_PASSWORD": mysql_password,
            "MYSQL_DATABASE": mysql_database,
        }.items()
        if not value
    ]
    if missing:
        raise ValueError(f"Missing required MySQL env vars: {', '.join(missing)}")

    return {
        "host": mysql_host,
        "port": mysql_port,
        "user": mysql_user,
        "password": mysql_password,
        "database": mysql_database,
        "charset": "utf8mb4",
        "unix_socket": mysql_socket,
        "connect_timeout": connect_timeout,
        "cursorclass": DictCursor,
        "autocommit": False,
    }


def _connect_mysql() -> pymysql.connections.Connection:
    try:
        return pymysql.connect(**_mysql_kwargs())
    except pymysql.MySQLError as error:
        raise RuntimeError(f"Unable to connect to MySQL: {error}") from error


def ensure_schema() -> None:
    connection = _connect_mysql()
    try:
        with connection.cursor() as cursor:
            for statement in (RAW_SQL, STANDARD_SQL):
                cursor.execute(statement)
        connection.commit()
    except pymysql.MySQLError as error:
        connection.rollback()
        raise RuntimeError(f"Failed to initialize CFTC tables: {error}") from error
    finally:
        connection.close()


def _parse_iso_date(value: str, label: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"{label} must use YYYY-MM-DD format") from error


def get_last_report_date(report_type: str) -> date | None:
    connection = _connect_mysql()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT MAX(report_date) AS max_report_date
                FROM cot_disaggregated
                WHERE report_type = %s
                """,
                (report_type,),
            )
            row = cursor.fetchone()
    except pymysql.MySQLError as error:
        raise RuntimeError(
            f"Failed to query last report_date for report_type={report_type}: {error}"
        ) from error
    finally:
        connection.close()

    if row is None or row["max_report_date"] is None:
        return None
    last_value = row["max_report_date"]
    if isinstance(last_value, datetime):
        return last_value.date()
    if isinstance(last_value, date):
        return last_value
    return _parse_iso_date(str(last_value), "max_report_date")


def resolve_date_window(
    *,
    report_type: str,
    start_date: str | None,
    end_date: str | None,
    use_incremental: bool,
    incremental_lookback_days: int,
    fallback_start_date: str,
    today: date | None = None,
) -> tuple[str | None, str | None]:
    if bool(start_date) != bool(end_date):
        raise ValueError("Both --start-date and --end-date must be supplied together")

    if start_date and end_date:
        start = _parse_iso_date(start_date, "start_date")
        end = _parse_iso_date(end_date, "end_date")
        if start > end:
            raise ValueError("start_date must not be after end_date")
        return start.isoformat(), end.isoformat()

    if not use_incremental:
        return None, None

    effective_today = today or date.today()
    fallback = _parse_iso_date(fallback_start_date, "fallback_start_date")
    latest = get_last_report_date(report_type)
    if latest is None:
        start = fallback
    else:
        start = max(fallback, latest - timedelta(days=incremental_lookback_days))
    return start.isoformat(), effective_today.isoformat()


def _extract_raw_identifiers(
    row: dict[str, Any],
) -> tuple[str | None, str | None, str | None, str | None, str | None]:
    report_date = row.get("report_date_as_yyyy_mm_dd") or row.get("report_date")
    if isinstance(report_date, str) and len(report_date) >= 10:
        report_date = report_date[:10]

    market_name = (
        row.get("market_and_exchange_names")
        or row.get("market_and_exchange_name")
        or row.get("market_name")
    )
    cftc_contract_market_code = (
        row.get("cftc_contract_market_code")
        or row.get("contract_market_code")
        or row.get("market_code")
    )
    commodity_code = row.get("commodity_code") or row.get("cftc_commodity_code")
    commodity_name = row.get("commodity_name") or row.get("commodity")
    return report_date, market_name, cftc_contract_market_code, commodity_code, commodity_name


def upsert_raw_rows(rows: list[dict[str, Any]], *, report_type: str) -> int:
    if not rows:
        return 0

    sql = """
        INSERT INTO cot_disaggregated_raw
            (report_date, market_name, cftc_contract_market_code, commodity_code, commodity_name, report_type, raw_json)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            market_name = VALUES(market_name),
            commodity_code = VALUES(commodity_code),
            commodity_name = VALUES(commodity_name),
            raw_json = VALUES(raw_json)
    """

    payloads: list[tuple[Any, ...]] = []
    for row in rows:
        report_date, market_name, market_code, commodity_code, commodity_name = _extract_raw_identifiers(row)
        if report_date is None or market_code is None:
            continue
        payloads.append(
            (
                report_date,
                market_name,
                market_code,
                commodity_code,
                commodity_name,
                report_type,
                json.dumps(row, ensure_ascii=False, default=str),
            )
        )

    if not payloads:
        logger.warning(
            "No valid rows to upsert into cot_disaggregated_raw for report_type=%s",
            report_type,
        )
        return 0

    connection = _connect_mysql()
    try:
        with connection.cursor() as cursor:
            cursor.executemany(sql, payloads)
        connection.commit()
    except pymysql.MySQLError as error:
        connection.rollback()
        raise RuntimeError(f"Failed to upsert cot_disaggregated_raw: {error}") from error
    finally:
        connection.close()
    return len(payloads)


def _dataframe_to_rows(df: pd.DataFrame, columns: list[str]) -> list[tuple[Any, ...]]:
    safe_df = df[columns].astype(object).where(df[columns].notna(), None)
    return [tuple(row) for row in safe_df.itertuples(index=False, name=None)]


def upsert_standard_rows(rows: list[dict[str, Any]], *, report_type: str) -> int:
    if not rows:
        return 0

    dataframe = rows_to_dataframe(rows, report_type=report_type)
    if dataframe.empty:
        return 0

    missing_columns = [column for column in STANDARD_COLUMNS if column not in dataframe.columns]
    for column in missing_columns:
        dataframe[column] = None

    sql_columns = ", ".join(STANDARD_COLUMNS)
    placeholders = ", ".join(["%s"] * len(STANDARD_COLUMNS))
    updates = ", ".join(
        f"{column} = VALUES({column})"
        for column in STANDARD_COLUMNS
        if column not in {"report_date", "cftc_contract_market_code", "report_type"}
    )
    sql = f"""
        INSERT INTO cot_disaggregated ({sql_columns})
        VALUES ({placeholders})
        ON DUPLICATE KEY UPDATE
            {updates},
            updated_at = CURRENT_TIMESTAMP
    """

    data_rows = _dataframe_to_rows(dataframe, STANDARD_COLUMNS)
    connection = _connect_mysql()
    try:
        with connection.cursor() as cursor:
            cursor.executemany(sql, data_rows)
        connection.commit()
    except pymysql.MySQLError as error:
        connection.rollback()
        raise RuntimeError(f"Failed to upsert cot_disaggregated: {error}") from error
    finally:
        connection.close()
    return len(data_rows)


def update_dataset(
    dataset_name: str,
    *,
    start_date: str | None = None,
    end_date: str | None = None,
    use_incremental: bool = True,
    incremental_lookback_days: int = 7,
    fallback_start_date: str = "2010-01-01",
    output_dir: str | Path = "data",
    save_raw_json: bool = False,
    retry_attempts: int = 3,
    retry_delay_seconds: float = 3.0,
) -> dict[str, int | str | None]:
    if dataset_name not in DATASET_CONFIG:
        raise ValueError(f"Unknown dataset: {dataset_name}")

    report_type = DATASET_CONFIG[dataset_name]["report_type"]
    resolved_start, resolved_end = resolve_date_window(
        report_type=report_type,
        start_date=start_date,
        end_date=end_date,
        use_incremental=use_incremental,
        incremental_lookback_days=incremental_lookback_days,
        fallback_start_date=fallback_start_date,
    )
    logger.info(
        "Updating %s with date window start=%s end=%s",
        dataset_name,
        resolved_start,
        resolved_end,
    )

    rows = download_dataset(
        dataset_name,
        start_date=resolved_start,
        end_date=resolved_end,
        output_dir=output_dir,
        save_raw_json=save_raw_json,
        retry_attempts=retry_attempts,
        retry_delay_seconds=retry_delay_seconds,
    )
    raw_count = upsert_raw_rows(rows, report_type=report_type)
    standard_count = upsert_standard_rows(rows, report_type=report_type)
    return {
        "dataset": dataset_name,
        "start_date": resolved_start,
        "end_date": resolved_end,
        "raw_rows": raw_count,
        "standard_rows": standard_count,
    }


def update_selected_datasets(dataset_name: str, **kwargs: Any) -> list[dict[str, int | str | None]]:
    selected: Iterable[str]
    if dataset_name == "all":
        selected = DATASET_CONFIG.keys()
    else:
        selected = (dataset_name,)

    results: list[dict[str, int | str | None]] = []
    for name in selected:
        results.append(update_dataset(name, **kwargs))
    return results


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Download CFTC disaggregated COT data and upsert raw + standard tables in MySQL."
    )
    parser.add_argument(
        "--dataset",
        choices=[*sorted(DATASET_CONFIG), "all"],
        default="all",
        help="Dataset to update.",
    )
    parser.add_argument("--start-date", help="Inclusive start date in YYYY-MM-DD.")
    parser.add_argument("--end-date", help="Inclusive end date in YYYY-MM-DD.")
    parser.add_argument(
        "--full-refresh",
        action="store_true",
        help="Disable incremental date filtering and fetch full dataset range.",
    )
    parser.add_argument(
        "--incremental-lookback-days",
        type=int,
        default=7,
        help="When incremental mode is used, start from (last_report_date - lookback_days).",
    )
    parser.add_argument(
        "--fallback-start-date",
        default="2010-01-01",
        help="Initial start date if no rows exist in cot_disaggregated.",
    )
    parser.add_argument("--output-dir", type=Path, default=Path("data"))
    parser.add_argument(
        "--save-raw-json",
        action="store_true",
        help="Persist raw API rows to data/raw/cftc_{dataset}.json.",
    )
    parser.add_argument(
        "--retry-attempts",
        type=int,
        default=3,
        help="Retry attempts for dataset-level download failures.",
    )
    parser.add_argument(
        "--retry-delay-seconds",
        type=float,
        default=3.0,
        help="Base retry delay in seconds (multiplied by attempt count).",
    )
    return parser


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    args = build_parser().parse_args()
    ensure_schema()
    results = update_selected_datasets(
        args.dataset,
        start_date=args.start_date,
        end_date=args.end_date,
        use_incremental=not args.full_refresh,
        incremental_lookback_days=args.incremental_lookback_days,
        fallback_start_date=args.fallback_start_date,
        output_dir=args.output_dir,
        save_raw_json=args.save_raw_json,
        retry_attempts=args.retry_attempts,
        retry_delay_seconds=args.retry_delay_seconds,
    )
    for result in results:
        logger.info("CFTC sync result: %s", result)


if __name__ == "__main__":
    main()
