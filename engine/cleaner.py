"""
Data cleaning for Outflow Decoder v2.

All cleaning rules from the original Colab + additional safety rules.
"""

from __future__ import annotations

import logging
from typing import Tuple

import pandas as pd

from utils import (
    drop_empty_unnamed_columns,
    drop_all_unnamed_columns,
    clean_key_series,
    find_first_blank_unique_id,
)

logger = logging.getLogger(__name__)


def clean_statement(df: pd.DataFrame) -> Tuple[pd.DataFrame, list[str]]:
    """
    Clean the statement sheet.
    Returns (cleaned_df, list_of_warning_messages).
    """
    warnings: list[str] = []
    logger.info("Cleaning started – statement (%d rows)", len(df))
    df = df.copy()

    df = drop_empty_unnamed_columns(df)
    df = drop_all_unnamed_columns(df)

    # Unique ID → string
    df["Unique ID"] = clean_key_series(df["Unique ID"])

    # Count & remove blank Unique IDs
    blank_row = find_first_blank_unique_id(df, "Unique ID")
    before = len(df)
    mask = (
        df["Unique ID"].notna()
        & (df["Unique ID"].str.strip() != "")
        & (df["Unique ID"].str.lower() != "nan")
    )
    df = df[mask].copy()
    removed_blank = before - len(df)
    if removed_blank:
        msg = (
            f"{removed_blank} record(s) with blank Unique ID were removed from statement"
            + (f" (first at row {blank_row})" if blank_row else "")
            + "."
        )
        warnings.append(msg)
        logger.info(msg)

    # Outflow → numeric, remove zeros
    df["Outflow"] = pd.to_numeric(df["Outflow"], errors="coerce").fillna(0)
    before = len(df)
    df = df[df["Outflow"] != 0].copy()
    removed_zero = before - len(df)
    if removed_zero:
        msg = f"{removed_zero} record(s) with zero Outflow were removed from statement."
        warnings.append(msg)
        logger.info(msg)

    # Completely blank rows
    before = len(df)
    df = df.dropna(how="all").copy()
    if len(df) < before:
        logger.info("Removed %d completely blank rows from statement", before - len(df))

    logger.info("Cleaning completed – statement (%d rows remaining)", len(df))
    return df, warnings


def clean_remita(df: pd.DataFrame) -> Tuple[pd.DataFrame, list[str]]:
    """Clean the Remita_outflow sheet."""
    warnings: list[str] = []
    logger.info("Cleaning started – Remita_outflow (%d rows)", len(df))
    df = df.copy()

    df = drop_empty_unnamed_columns(df)
    df = drop_all_unnamed_columns(df)

    df["Unique ID"] = clean_key_series(df["Unique ID"])

    blank_row = find_first_blank_unique_id(df, "Unique ID")
    before = len(df)
    mask = (
        df["Unique ID"].notna()
        & (df["Unique ID"].str.strip() != "")
        & (df["Unique ID"].str.lower() != "nan")
    )
    df = df[mask].copy()
    removed_blank = before - len(df)
    if removed_blank:
        msg = (
            f"{removed_blank} record(s) with blank Unique ID were removed from Remita_outflow"
            + (f" (first at row {blank_row})" if blank_row else "")
            + "."
        )
        warnings.append(msg)
        logger.info(msg)

    before = len(df)
    df = df.dropna(how="all").copy()
    if len(df) < before:
        logger.info("Removed %d completely blank rows from Remita_outflow", before - len(df))

    logger.info("Cleaning completed – Remita_outflow (%d rows remaining)", len(df))
    return df, warnings
