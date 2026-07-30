"""
Shared helpers for Outflow Decoder v2.
"""

from __future__ import annotations

import logging
from typing import List

import pandas as pd

logger = logging.getLogger(__name__)


def drop_empty_unnamed_columns(df: pd.DataFrame) -> pd.DataFrame:
    cols = [
        c for c in df.columns
        if "unnamed" in str(c).lower() and df[c].isnull().all()
    ]
    if cols:
        logger.info("Dropping empty Unnamed columns: %s", cols)
        df = df.drop(columns=cols)
    return df


def drop_all_unnamed_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Drop every column whose name contains 'Unnamed' (even if not empty)."""
    cols = [c for c in df.columns if "unnamed" in str(c).lower()]
    if cols:
        logger.info("Dropping all Unnamed columns: %s", cols)
        df = df.drop(columns=cols)
    return df


def clean_key_series(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip()


def find_first_blank_unique_id(df: pd.DataFrame, col: str = "Unique ID") -> int | None:
    """Return 1-based Excel-style row number of the first blank Unique ID, or None."""
    for idx, val in enumerate(df[col].tolist()):
        s = str(val).strip().lower()
        if s == "" or s == "nan" or s == "none":
            # +2 because header is row 1 and pandas is 0-based
            return idx + 2
    return None


def find_first_non_numeric(df: pd.DataFrame, col: str) -> tuple[int, str] | None:
    """Return (1-based row, original value) of first non-numeric entry."""
    for idx, val in enumerate(df[col].tolist()):
        try:
            if pd.isna(val):
                continue
            float(val)
        except (ValueError, TypeError):
            return idx + 2, str(val)
    return None
