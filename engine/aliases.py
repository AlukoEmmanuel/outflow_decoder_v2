"""
Column & Sheet Alias Engine.

Maps many real-world column/sheet name variations to the logical fields
expected by the reconciliation engine.  This is the primary reason users
were seeing generic errors — their files used "Name 1" instead of "Name".
"""

from __future__ import annotations

import logging
from typing import Dict, List, Optional, Tuple

import pandas as pd

from config import COLUMN_ALIASES, SHEET_ALIASES, SHEET_STATEMENT, SHEET_REMITA_OUTFLOW

logger = logging.getLogger(__name__)


class AliasResolutionError(Exception):
    """Raised when a required logical field cannot be mapped to any column."""

    def __init__(
        self,
        logical_field: str,
        sheet_name: str,
        accepted: List[str],
        available: List[str],
    ):
        self.logical_field = logical_field
        self.sheet_name = sheet_name
        self.accepted = accepted
        self.available = available
        super().__init__(self._format())

    def _format(self) -> str:
        accepted_list = "\n".join(f"  • {a}" for a in self.accepted)
        available_list = ", ".join(self.available[:15]) or "(none)"
        return (
            f"Required Column Missing\n\n"
            f"Worksheet: {self.sheet_name}\n"
            f"Logical Field: {self.logical_field}\n\n"
            f"Accepted Column Names:\n{accepted_list}\n\n"
            f"Columns found in this worksheet:\n  {available_list}\n\n"
            f"Suggested Fix:\n"
            f"Rename one of your columns to match an accepted name "
            f"(for example rename your name column to “Name” or “Name 1”) "
            f"and upload the workbook again."
        )


def normalize(name: str) -> str:
    """Lower-case, strip, collapse internal whitespace for comparison."""
    return " ".join(str(name).lower().strip().split())


def resolve_sheet_name(
    available_sheets: List[str],
    canonical: str,
) -> str:
    """
    Return the actual sheet name from the workbook that matches the
    canonical name (via alias list).  Raises a clear error if not found.
    """
    aliases = SHEET_ALIASES.get(canonical, [canonical])
    normalized_aliases = {normalize(a) for a in aliases}

    for sheet in available_sheets:
        if normalize(sheet) in normalized_aliases:
            logger.info("Sheet alias resolved: '%s' → '%s'", sheet, canonical)
            return sheet

    available_fmt = "\n".join(f"  • {s}" for s in available_sheets) or "  (none)"
    raise ValueError(
        f"Worksheet Missing\n\n"
        f"Required worksheet:\n  {canonical}\n\n"
        f"Available worksheets in your file:\n{available_fmt}\n\n"
        f"Suggested Fix:\n"
        f"Rename the correct worksheet to exactly “{canonical}” "
        f"(case-sensitive preferred) and upload again."
    )


def resolve_column(
    df: pd.DataFrame,
    logical_field: str,
    sheet_name: str,
) -> str:
    """
    Find the real column name in `df` that corresponds to `logical_field`.
    Returns the actual column name present in the DataFrame.
    """
    accepted = COLUMN_ALIASES.get(logical_field, [logical_field])
    normalized_accepted = {normalize(a) for a in accepted}

    for col in df.columns:
        if normalize(str(col)) in normalized_accepted:
            if str(col) != logical_field:
                logger.info(
                    "Column alias resolved in '%s': '%s' → '%s'",
                    sheet_name, col, logical_field,
                )
            return str(col)

    raise AliasResolutionError(
        logical_field=logical_field,
        sheet_name=sheet_name,
        accepted=accepted,
        available=[str(c) for c in df.columns],
    )


def apply_column_aliases(
    df: pd.DataFrame,
    required_fields: List[str],
    sheet_name: str,
) -> Tuple[pd.DataFrame, Dict[str, str]]:
    """
    Rename columns in `df` so that logical field names are used.
    Returns (renamed DataFrame, mapping of logical → original name).
    """
    mapping: Dict[str, str] = {}
    rename_dict: Dict[str, str] = {}

    for field in required_fields:
        actual = resolve_column(df, field, sheet_name)
        mapping[field] = actual
        if actual != field:
            rename_dict[actual] = field

    if rename_dict:
        df = df.rename(columns=rename_dict)
        logger.info("Applied column renames in '%s': %s", sheet_name, rename_dict)

    return df, mapping
