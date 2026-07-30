"""
Configuration constants for Outflow Decoder v2.
"""

from typing import Final, Dict, List

# ---------------------------------------------------------------------------
# Input sheet names (canonical)
# ---------------------------------------------------------------------------
SHEET_STATEMENT: Final[str] = "statement"
SHEET_REMITA_OUTFLOW: Final[str] = "Remita_outflow"

# Sheet name aliases (case-insensitive matching)
SHEET_ALIASES: Final[Dict[str, List[str]]] = {
    SHEET_STATEMENT: [
        "statement", "Statement", "STATEMENT",
        "bank statement", "Bank Statement", "st",
    ],
    SHEET_REMITA_OUTFLOW: [
        "Remita_outflow", "remita_outflow", "Remita Outflow",
        "RemitaOutflow", "REMITA_OUTFLOW", "remita outflow",
    ],
}

# ---------------------------------------------------------------------------
# Logical fields → accepted column name aliases
# ---------------------------------------------------------------------------
COLUMN_ALIASES: Final[Dict[str, List[str]]] = {
    "Unique ID": [
        "Unique ID", "UniqueID", "Unique_Id", "Unique Id",
        "Reference ID", "Reference Number", "Transaction ID",
        "unique id", "UNIQUE ID", "unique_id", "Ref ID", "Ref. ID",
    ],
    "Outflow": [
        "Outflow", "Debit", "Amount", "Debit Amount", "Paid Amount",
        "outflow", "OUTFLOW", "debit", "amount",
    ],
    "Name": [
        "Name", "Name 1", "Name1", "Employee Name", "Beneficiary Name",
        "Staff Name", "Receiver Name", "Account Name",
        "name", "NAME", "Name 2", "Full Name",
    ],
    "Mandate No": [
        "Mandate No", "Mandate Number", "Mandate", "Mandate_No",
        "MandateNo", "mandate no", "MANDATE NO", "Mandate No.",
    ],
}

# ---------------------------------------------------------------------------
# Output sheet names (must remain identical)
# ---------------------------------------------------------------------------
OUT_MATCHED: Final[str] = "Matched_Decoded"
OUT_UNMATCHED: Final[str] = "Unmatched_Undecoded"
OUT_DUP_NAMES: Final[str] = "Duplicate_Names"
OUT_DUP_UNIQUE_IDS: Final[str] = "Duplicate_Unique_IDs"

DEFAULT_OUTPUT_FILENAME: Final[str] = "Decoded_Outflow_Report.xlsx"

# ---------------------------------------------------------------------------
# Limits
# ---------------------------------------------------------------------------
MAX_UPLOAD_BYTES: Final[int] = 50 * 1024 * 1024  # 50 MB

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
LOG_FORMAT: Final[str] = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
LOG_DATE_FORMAT: Final[str] = "%Y-%m-%d %H:%M:%S"
