from __future__ import annotations

import os
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from src.models import JobRecord
from src.utils.logging_utils import get_logger

logger = get_logger("excel_exporter")

HEADER_FILL = PatternFill("solid", fgColor="1F4E79")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=10)
BEST_FILL = PatternFill("solid", fgColor="E2EFDA")
ALT_FILL = PatternFill("solid", fgColor="F2F2F2")
BORDER_SIDE = Side(style="thin", color="CCCCCC")
THIN_BORDER = Border(
    left=BORDER_SIDE, right=BORDER_SIDE, top=BORDER_SIDE, bottom=BORDER_SIDE
)

DISPLAY_COLUMNS = [
    "run_date", "source", "searched_role", "matched_keyword",
    "title", "company", "location",
    "posted_text", "posted_date", "salary_text",
    "job_type", "work_mode", "experience_text",
    "description", "skills",
    "apply_method", "apply_email", "apply_url", "phone_or_whatsapp",
    "source_url", "score", "priority_score", "priority_notes",
    "company_review_rating", "notes",
]


def records_to_df(records: list[JobRecord]) -> pd.DataFrame:
    rows = [r.to_dict() for r in records]
    if not rows:
        return pd.DataFrame(columns=DISPLAY_COLUMNS)
    df = pd.DataFrame(rows)
    # reorder columns
    cols = [c for c in DISPLAY_COLUMNS if c in df.columns]
    extra = [c for c in df.columns if c not in cols]
    return df[cols + extra]


def export_excel(
    all_records: list[JobRecord],
    deduped_records: list[JobRecord],
    previous_records: list[JobRecord] | None,
    errors: list[dict],
    output_dir: str = "output",
    run_date: date | None = None,
) -> str:
    run_date = run_date or date.today()
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    preferred_path = out_path / f"jobs_{run_date}.xlsx"

    df_all = records_to_df(all_records)
    df_deduped = records_to_df(deduped_records)

    best_count = min(50, len(deduped_records))
    df_best = records_to_df(deduped_records[:best_count])

    df_summary = _build_summary(deduped_records)
    df_compare = _build_comparison(deduped_records, previous_records or [])
    df_errors = pd.DataFrame(errors) if errors else pd.DataFrame(columns=["source", "error", "url", "timestamp"])

    last_error: PermissionError | None = None
    for file_path in _candidate_output_paths(out_path, run_date):
        try:
            with pd.ExcelWriter(str(file_path), engine="openpyxl") as writer:
                df_all.to_excel(writer, sheet_name="all_jobs", index=False)
                df_deduped.to_excel(writer, sheet_name="deduped_jobs", index=False)
                df_best.to_excel(writer, sheet_name="best_matches", index=False)
                df_summary.to_excel(writer, sheet_name="summary", index=False)
                df_compare.to_excel(writer, sheet_name="new_vs_previous", index=False)
                df_errors.to_excel(writer, sheet_name="errors", index=False)

            _apply_formatting(str(file_path))
            if file_path != preferred_path:
                logger.warning(
                    "Default Excel file was unavailable, exported to fallback path: %s",
                    file_path,
                )
            logger.info("Excel exported: %s", file_path)
            return str(file_path)
        except PermissionError as exc:
            last_error = exc
            logger.warning("Excel file is locked or unavailable: %s", file_path)

    if last_error is not None:
        raise last_error
    raise PermissionError(f"Unable to write Excel output in {out_path}")


def _candidate_output_paths(output_dir: Path, run_date: date) -> list[Path]:
    base_name = f"jobs_{run_date}"
    timestamp = datetime.now().strftime("%H%M%S")

    candidates = [output_dir / f"{base_name}.xlsx"]
    candidates.append(output_dir / f"{base_name}_{timestamp}.xlsx")
    candidates.extend(output_dir / f"{base_name}_{timestamp}_{idx}.xlsx" for idx in range(1, 6))
    return candidates


def _build_summary(records: list[JobRecord]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame({"metric": [], "value": []})

    rows: list[dict] = [
        {"metric": "Total Jobs (deduped)", "value": len(records)},
    ]

    # by source
    by_source = pd.Series([r.source for r in records]).value_counts()
    for src, cnt in by_source.items():
        rows.append({"metric": f"Jobs from {src}", "value": cnt})

    # by role
    by_role = pd.Series([r.searched_role for r in records]).value_counts()
    for role, cnt in by_role.items():
        rows.append({"metric": f"Role: {role}", "value": cnt})

    # by location (top 10)
    by_loc = pd.Series([r.location or "Unknown" for r in records]).value_counts().head(10)
    for loc, cnt in by_loc.items():
        rows.append({"metric": f"Location: {loc}", "value": cnt})

    # apply stats
    with_email = sum(1 for r in records if r.apply_email)
    with_link = sum(1 for r in records if r.apply_url)
    no_desc = sum(1 for r in records if not r.description)

    rows.append({"metric": "Jobs with Email Apply", "value": with_email})
    rows.append({"metric": "Jobs with Apply Link", "value": with_link})
    rows.append({"metric": "Jobs Missing Description", "value": no_desc})

    return pd.DataFrame(rows)


def _build_comparison(
    current: list[JobRecord], previous: list[JobRecord]
) -> pd.DataFrame:
    current_urls = {r.source_url for r in current if r.source_url}
    previous_urls = {r.source_url for r in previous if r.source_url}

    new_jobs = [r for r in current if r.source_url not in previous_urls]
    seen_jobs = [r for r in current if r.source_url in previous_urls]

    rows: list[dict] = []
    for r in new_jobs:
        rows.append({"status": "NEW", "title": r.title, "company": r.company, "source_url": r.source_url})
    for r in seen_jobs:
        rows.append({"status": "SEEN_BEFORE", "title": r.title, "company": r.company, "source_url": r.source_url})

    if not rows:
        return pd.DataFrame({"status": [], "title": [], "company": [], "source_url": []})
    return pd.DataFrame(rows)


def _apply_formatting(file_path: str) -> None:
    try:
        wb = load_workbook(file_path)
        for ws in wb.worksheets:
            _format_sheet(ws)
        wb.save(file_path)
    except Exception as exc:
        logger.warning("Excel formatting failed: %s", exc)


def _format_sheet(ws: Any) -> None:
    from openpyxl.worksheet.worksheet import Worksheet
    if ws.max_row < 1:
        return

    # Format header row
    for cell in ws[1]:
        cell.font = HEADER_FONT
        cell.fill = HEADER_FILL
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = THIN_BORDER

    # Format data rows
    for row_idx, row in enumerate(ws.iter_rows(min_row=2), start=2):
        fill = ALT_FILL if row_idx % 2 == 0 else None
        for cell in row:
            if fill:
                cell.fill = fill
            cell.border = THIN_BORDER
            cell.alignment = Alignment(vertical="top", wrap_text=False)

    # Auto-size columns (capped)
    for col_cells in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col_cells[0].column)
        for cell in col_cells:
            try:
                val_len = len(str(cell.value or ""))
                if val_len > max_len:
                    max_len = val_len
            except Exception:
                pass
        adjusted = min(max_len + 4, 60)
        ws.column_dimensions[col_letter].width = max(adjusted, 10)

    ws.freeze_panes = "A2"
