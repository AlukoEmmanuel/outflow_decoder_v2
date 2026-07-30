"""
Enterprise Validation Engine for Outflow Decoder v2.

Every failure produces a clear, actionable message that tells the user
exactly what is wrong, where it is, and how to fix it.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd

from aliases import (
    apply_column_aliases,
    resolve_sheet_name,
    AliasResolutionError,
)
from config import (
    SHEET_STATEMENT,
    SHEET_REMITA_OUTFLOW,
    MAX_UPLOAD_BYTES,
)
from utils import find_first_blank_unique_id, find_first_non_numeric

logger = logging.getLogger(__name__)


class ValidationError(Exception):
    """Structured validation failure with a user-friendly message."""

    def __init__(self, title: str, message: str, stage: str = "Validation"):
        self.title = title
        self.message = message
        self.stage = stage
        super().__init__(f"{title}: {message}")

    def to_dict(self) -> Dict[str, str]:
        return {
            "title": self.title,
            "message": self.message,
            "stage": self.stage,
        }


# ---------------------------------------------------------------------------
# File-level checks
# ---------------------------------------------------------------------------

def validate_file_extension(filename: str) -> None:
    ext = Path(filename).suffix.lower()
    if ext not in {".xlsx", ".xls"}:
        raise ValidationError(
            title="Unsupported File Type",
            message=(
                "Only Excel workbooks (.xlsx or .xls) are supported.\n\n"
                f"You uploaded a file with extension “{ext or '(none)'}”.\n\n"
                "Please save your data as an Excel workbook and try again."
            ),
            stage="File Validation",
        )


def validate_file_size(size_bytes: int) -> None:
    if size_bytes > MAX_UPLOAD_BYTES:
        mb = size_bytes / (1024 * 1024)
        raise ValidationError(
            title="File Too Large",
            message=(
                f"The uploaded workbook is {mb:.1f} MB.\n"
                "Maximum allowed size is 50 MB.\n\n"
                "Please reduce the file size (remove unnecessary sheets or columns) "
                "and upload again."
            ),
            stage="File Validation",
        )


def open_workbook(path: Path) -> pd.ExcelFile:
    try:
        return pd.ExcelFile(path)
    except Exception as exc:
        logger.warning("Failed to open workbook: %s", exc)
        raise ValidationError(
            title="Workbook Could Not Be Opened",
            message=(
                "The uploaded workbook could not be opened.\n\n"
                "Possible reasons:\n"
                "  • Workbook is corrupted\n"
                "  • Workbook is password-protected\n"
                "  • Workbook is still open in Excel\n"
                "  • Workbook was exported incorrectly\n\n"
                "Suggested Fix:\n"
                "Close the file in Excel (if open), re-export it as .xlsx, "
                "and upload again."
            ),
            stage="Workbook Validation",
        ) from exc


# ---------------------------------------------------------------------------
# Sheet & column validation + alias application
# ---------------------------------------------------------------------------

def validate_and_prepare(
    path: Path,
) -> Dict[str, Any]:
    """
    Full validation pipeline.

    Returns a dict containing the cleaned DataFrames ready for matching,
    plus diagnostic metadata.
    """
    logger.info("Validation started for %s", path.name)

    xl = open_workbook(path)
    available_sheets = xl.sheet_names
    logger.info("Available sheets: %s", available_sheets)

    # Resolve actual sheet names via aliases
    try:
        st_sheet = resolve_sheet_name(available_sheets, SHEET_STATEMENT)
        rem_sheet = resolve_sheet_name(available_sheets, SHEET_REMITA_OUTFLOW)
    except ValueError as exc:
        raise ValidationError(
            title="Worksheet Missing",
            message=str(exc),
            stage="Worksheet Validation",
        ) from exc

    # Load
    try:
        statement = pd.read_excel(path, sheet_name=st_sheet)
        remita = pd.read_excel(path, sheet_name=rem_sheet)
    except Exception as exc:
        logger.exception("Failed reading sheets")
        raise ValidationError(
            title="Worksheet Read Error",
            message=(
                f"Could not read the worksheets from the workbook.\n\n"
                f"Technical detail (for support): {exc}"
            ),
            stage="Worksheet Validation",
        ) from exc

    # Empty sheet checks
    if statement.empty or (len(statement) == 0):
        raise ValidationError(
            title="Empty Worksheet",
            message=(
                f"Worksheet “{st_sheet}” contains no transaction records.\n\n"
                "Nothing can be processed. Please check the source data."
            ),
            stage="Data Validation",
        )
    if remita.empty or (len(remita) == 0):
        raise ValidationError(
            title="Empty Worksheet",
            message=(
                f"Worksheet “{rem_sheet}” contains no transaction records.\n\n"
                "Nothing can be processed. Please check the source data."
            ),
            stage="Data Validation",
        )

    # Apply column aliases (this is the key fix for "Name 1" etc.)
    try:
        statement, st_map = apply_column_aliases(
            statement,
            required_fields=["Unique ID", "Outflow"],
            sheet_name=st_sheet,
        )
        remita, rem_map = apply_column_aliases(
            remita,
            required_fields=["Unique ID", "Name", "Mandate No"],
            sheet_name=rem_sheet,
        )
    except AliasResolutionError as exc:
        raise ValidationError(
            title="Required Column Missing",
            message=str(exc),
            stage="Column Validation",
        ) from exc

    # Empty column checks
    for col, label, sheet in [
        ("Unique ID", "Unique ID", st_sheet),
        ("Outflow", "Outflow", st_sheet),
        ("Unique ID", "Unique ID", rem_sheet),
        ("Name", "Name", rem_sheet),
        ("Mandate No", "Mandate No", rem_sheet),
    ]:
        df = statement if sheet == st_sheet else remita
        if col in df.columns and df[col].dropna().empty:
            raise ValidationError(
                title="Empty Column",
                message=(
                    f"Column “{label}” in worksheet “{sheet}” contains no usable data.\n\n"
                    "All values are blank. Please check the source export."
                ),
                stage="Data Validation",
            )

    # Non-numeric Outflow detection (warning-level, still try to proceed after coercion)
    non_num = find_first_non_numeric(statement, "Outflow")
    non_numeric_warning: Optional[str] = None
    if non_num:
        row, val = non_num
        non_numeric_warning = (
            f"Non-numeric values detected in column “Outflow” "
            f"(first occurrence at row {row}, value “{val}”). "
            "Those cells will be treated as zero."
        )
        logger.warning(non_numeric_warning)

    logger.info("Validation completed successfully")
    return {
        "statement": statement,
        "remita": remita,
        "statement_sheet": st_sheet,
        "remita_sheet": rem_sheet,
        "column_map_statement": st_map,
        "column_map_remita": rem_map,
        "warnings": [non_numeric_warning] if non_numeric_warning else [],
        "available_sheets": available_sheets,
    }
