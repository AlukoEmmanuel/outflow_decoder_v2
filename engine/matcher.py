"""
Matching engine – business logic identical to the original Colab notebook.
"""

from __future__ import annotations

import logging
from typing import Tuple

import pandas as pd

logger = logging.getLogger(__name__)


def match_transactions(
    statement: pd.DataFrame,
    remita: pd.DataFrame,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Outer merge on Unique ID (exact same logic as the working Colab).

    matched   = rows present in both
    unmatched = rows present in only one side
    """
    logger.info("Matching started")

    remita_subset = remita[["Unique ID", "Name", "Mandate No"]].copy()

    merged = pd.merge(
        statement,
        remita_subset,
        on="Unique ID",
        how="outer",
        indicator=True,
    )

    matched = merged[merged["_merge"] == "both"].drop(columns=["_merge"])
    unmatched = merged[merged["_merge"] != "both"].drop(columns=["_merge"])

    logger.info(
        "Matching completed – Matched: %d | Unmatched: %d",
        len(matched), len(unmatched),
    )
    return matched, unmatched


def find_duplicate_names(remita: pd.DataFrame) -> pd.DataFrame:
    if "Name" not in remita.columns:
        return pd.DataFrame()
    dups = remita[remita.duplicated(subset=["Name"], keep=False)].copy()
    logger.info("Duplicate Names: %d rows", len(dups))
    return dups


def find_duplicate_unique_ids(remita: pd.DataFrame) -> pd.DataFrame:
    if "Unique ID" not in remita.columns:
        return pd.DataFrame()
    dups = remita[remita.duplicated(subset=["Unique ID"], keep=False)].copy()
    logger.info("Duplicate Unique IDs: %d rows", len(dups))
    return dups
