"""
Outflow Decoder v2 – orchestration engine.

Coordinates validation → cleaning → matching → export while collecting
rich diagnostics for the UI.  Core matching logic is unchanged.
"""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any, Dict

import pandas as pd

from cleaner import clean_statement, clean_remita
from config import DEFAULT_OUTPUT_FILENAME, OUT_MATCHED, OUT_UNMATCHED, OUT_DUP_NAMES, OUT_DUP_UNIQUE_IDS
from exporter import export_report
from matcher import match_transactions, find_duplicate_names, find_duplicate_unique_ids
from validator import validate_and_prepare, ValidationError

logger = logging.getLogger(__name__)


def decode_outflow(
    workbook_path: str | Path,
    output_path: str | Path | None = None,
) -> Dict[str, Any]:
    """
    Full pipeline.  Returns a structured result dictionary that the
    Flask layer can use for both success summaries and precise errors.

    On success the dict contains:
        success, report_path, summary, warnings, stages

    On failure a ValidationError is raised (caller converts to JSON).
    """
    start = time.perf_counter()
    stages: list[dict] = []

    def mark(stage: str, status: str = "completed", detail: str = "") -> None:
        stages.append({"stage": stage, "status": status, "detail": detail})
        logger.info("Stage [%s] %s %s", stage, status, detail)

    path = Path(workbook_path)
    if output_path is None:
        output_path = Path.cwd() / DEFAULT_OUTPUT_FILENAME
    else:
        output_path = Path(output_path)

    all_warnings: list[str] = []

    # ------------------------------------------------------------------
    # 1. Validation (includes alias resolution)
    # ------------------------------------------------------------------
    mark("Validating Workbook", "running")
    prepared = validate_and_prepare(path)
    mark("Validating Workbook", "completed")
    mark("Checking Worksheets", "completed",
         f"Found “{prepared['statement_sheet']}” and “{prepared['remita_sheet']}”")
    mark("Checking Columns", "completed", "All required columns resolved via aliases")

    statement = prepared["statement"]
    remita = prepared["remita"]
    all_warnings.extend(prepared.get("warnings", []))

    # ------------------------------------------------------------------
    # 2. Cleaning
    # ------------------------------------------------------------------
    mark("Cleaning Data", "running")
    statement, st_warns = clean_statement(statement)
    remita, rem_warns = clean_remita(remita)
    all_warnings.extend(st_warns)
    all_warnings.extend(rem_warns)
    mark("Cleaning Data", "completed",
         f"Statement: {len(statement)} rows · Remita: {len(remita)} rows")

    if statement.empty and remita.empty:
        raise ValidationError(
            title="No Usable Records",
            message=(
                "After cleaning, both worksheets contain zero usable records.\n\n"
                "Possible causes:\n"
                "  • All Outflow values were zero\n"
                "  • All Unique IDs were blank\n"
                "  • The source export contained only headers\n\n"
                "Please check the original data and try again."
            ),
            stage="Cleaning",
        )

    # ------------------------------------------------------------------
    # 3. Matching (original algorithm)
    # ------------------------------------------------------------------
    mark("Matching Transactions", "running")
    matched, unmatched = match_transactions(statement, remita)
    mark("Matching Transactions", "completed",
         f"Matched: {len(matched)} · Unmatched: {len(unmatched)}")

    # ------------------------------------------------------------------
    # 4. Duplicates
    # ------------------------------------------------------------------
    mark("Detecting Duplicates", "running")
    dup_names = find_duplicate_names(remita)
    dup_ids = find_duplicate_unique_ids(remita)
    mark("Detecting Duplicates", "completed",
         f"Duplicate Names: {len(dup_names)} · Duplicate IDs: {len(dup_ids)}")

    if len(dup_names) > 0:
        all_warnings.append(
            f"Duplicate employee names detected ({len(dup_names)} rows). "
            "See worksheet “Duplicate_Names”."
        )
    if len(dup_ids) > 0:
        all_warnings.append(
            f"Duplicate Unique IDs detected ({len(dup_ids)} rows). "
            "See worksheet “Duplicate_Unique_IDs”."
        )

    # ------------------------------------------------------------------
    # 5. Balance check
    # ------------------------------------------------------------------
    statement_total = float(statement["Outflow"].sum()) if "Outflow" in statement.columns else 0.0
    matched_total = float(matched["Outflow"].sum()) if "Outflow" in matched.columns and not matched.empty else 0.0
    difference = statement_total - matched_total
    balanced = abs(difference) < 0.005  # tolerance for floating point

    # ------------------------------------------------------------------
    # 6. Export
    # ------------------------------------------------------------------
    mark("Generating Workbook", "running")
    sheets = {
        OUT_MATCHED: matched,
        OUT_UNMATCHED: unmatched,
        OUT_DUP_NAMES: dup_names,
        OUT_DUP_UNIQUE_IDS: dup_ids,
    }
    report_path = export_report(sheets, output_path)
    mark("Generating Workbook", "completed")
    mark("Preparing Download", "completed")

    elapsed = time.perf_counter() - start

    summary = {
        "statement_records": len(statement),
        "remita_records": len(remita),
        "matched_records": len(matched),
        "unmatched_records": len(unmatched),
        "duplicate_names": len(dup_names),
        "duplicate_unique_ids": len(dup_ids),
        "statement_outflow_total": round(statement_total, 2),
        "matched_outflow_total": round(matched_total, 2),
        "difference": round(difference, 2),
        "balanced": balanced,
        "processing_seconds": round(elapsed, 2),
        "success_rate_pct": round(
            (len(matched) / len(statement) * 100) if len(statement) else 0, 1
        ),
    }

    logger.info(
        "Decode finished in %.2fs | matched=%d unmatched=%d balanced=%s",
        elapsed, len(matched), len(unmatched), balanced,
    )

    return {
        "success": True,
        "report_path": str(report_path),
        "summary": summary,
        "warnings": all_warnings,
        "stages": stages,
    }
