"""
Excel export for Outflow Decoder v2.
Output structure is intentionally unchanged.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict

import pandas as pd

from config import (
    OUT_MATCHED,
    OUT_UNMATCHED,
    OUT_DUP_NAMES,
    OUT_DUP_UNIQUE_IDS,
)

logger = logging.getLogger(__name__)


def export_report(
    sheets: Dict[str, pd.DataFrame],
    output_path: Path | str,
) -> Path:
    output = Path(output_path).expanduser().resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    order = [OUT_MATCHED, OUT_UNMATCHED, OUT_DUP_NAMES, OUT_DUP_UNIQUE_IDS]

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        for name in order:
            df = sheets.get(name, pd.DataFrame())
            df.to_excel(writer, sheet_name=name, index=False)
            logger.debug("Wrote %s (%d rows)", name, len(df))

    logger.info("Report exported → %s", output)
    return output
