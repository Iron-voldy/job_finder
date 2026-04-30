from __future__ import annotations

import sys
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

# Ensure the project root is on sys.path when run directly
ROOT = Path(__file__).parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.cli import prompt_roles, prompt_roles_from_args
from src.config import get_config
from src.dedupe import deduplicate
from src.exporters.excel_exporter import export_excel
from src.models import JobRecord
from src.scoring import score_records
from src.sources.topjobs import TopJobsSource
from src.sources.ikman import IkmanSource
from src.sources.jobseeker import JobseekerSource
from src.sources.whatsapp_exports import WhatsAppExportSource
from src.sources.xpressjobs import XpressJobsSource
from src.storage.history_store import load_previous, save_history
from src.storage.snapshots import save_processed
from src.utils.logging_utils import setup_logging, get_logger
from src.utils.role_expansion import expand_roles, all_keywords


def run(roles: list[str]) -> None:
    cfg = get_config()
    log_cfg = cfg.logging_cfg
    setup_logging(
        level=log_cfg.get("level", "INFO"),
        log_dir=log_cfg.get("directory", "logs"),
    )
    logger = get_logger("main")

    run_date = date.today()
    logger.info("=== Job Find Run: %s ===", run_date)
    logger.info("Roles requested: %s", roles)

    # --- Role expansion ---
    expansion = expand_roles(roles)
    keywords = all_keywords(expansion)
    logger.info("Total unique search keywords: %d", len(keywords))

    # --- Source initialization ---
    sources_cfg = cfg.sources
    active_sources = []

    if sources_cfg.get("topjobs", {}).get("enabled", True):
        active_sources.append(TopJobsSource(sources_cfg["topjobs"]))
    if sources_cfg.get("ikman", {}).get("enabled", True):
        active_sources.append(IkmanSource(sources_cfg["ikman"]))
    if sources_cfg.get("jobseeker", {}).get("enabled", True):
        active_sources.append(JobseekerSource(sources_cfg["jobseeker"]))
    if sources_cfg.get("whatsapp_exports", {}).get("enabled", True):
        active_sources.append(WhatsAppExportSource(sources_cfg["whatsapp_exports"]))
    if sources_cfg.get("xpressjobs", {}).get("enabled", False):
        active_sources.append(XpressJobsSource(sources_cfg["xpressjobs"]))

    logger.info("Active sources: %s", [s.source_name for s in active_sources])

    # --- Collect jobs ---
    all_records: list[JobRecord] = []
    errors: list[dict] = []

    for source in active_sources:
        logger.info("--- Scraping: %s ---", source.source_name)
        for role, role_keywords in expansion.items():
            try:
                records = source.search(role_keywords, searched_role=role)
                for rec in records:
                    rec.run_date = run_date
                    if not rec.searched_role:
                        rec.searched_role = role
                all_records.extend(records)
                logger.info(
                    "[%s] Role '%s': %d records collected",
                    source.source_name, role, len(records),
                )
            except Exception as exc:
                msg = f"{source.source_name} failed for role '{role}': {exc}"
                logger.error(msg)
                errors.append({
                    "source": source.source_name,
                    "error": str(exc),
                    "url": "",
                    "timestamp": datetime.now().isoformat(),
                })

    logger.info("Total raw records: %d", len(all_records))

    # --- Freshness filter ---
    scoring_cfg = cfg.scoring
    recent_days = int(scoring_cfg.get("fresh_posting_days", 7))
    before_recent_filter = len(all_records)
    all_records = _filter_recent_records(all_records, run_date, recent_days)
    ignored_old_or_unknown = before_recent_filter - len(all_records)
    logger.info(
        "Freshness filter: kept %d records from last %d days, ignored %d older/undated records",
        len(all_records), recent_days, ignored_old_or_unknown,
    )

    if not all_records:
        logger.warning("No recent records collected after filtering to last %d days.", recent_days)
        print(f"\nNo jobs were found from the last {recent_days} days. This may be due to:")
        print("  - Network connectivity issues")
        print("  - The job sites may have changed their HTML structure")
        print("  - No fresh matching jobs available right now")
        print(f"\nCheck logs/run_{run_date}.log for details.")

    # --- Deduplication ---
    dedup_cfg = cfg.deduplication
    deduped = deduplicate(all_records, fuzzy_threshold=dedup_cfg.get("fuzzy_threshold", 85))
    logger.info("After deduplication: %d records", len(deduped))

    # --- Scoring ---
    scored = score_records(deduped, expansion, weights=scoring_cfg)
    logger.info("Top 5 jobs:")
    for i, rec in enumerate(scored[:5], 1):
        logger.info("  %d. [%.1f] %s @ %s (%s)", i, rec.score, rec.title, rec.company, rec.source)

    # --- Load previous run for comparison ---
    previous_records = load_previous(run_date=run_date)

    # --- Export ---
    out_cfg = cfg.output
    output_dir = out_cfg.get("directory", "output")
    excel_path = export_excel(
        all_records=all_records,
        deduped_records=scored,
        previous_records=previous_records,
        errors=errors,
        output_dir=output_dir,
        run_date=run_date,
    )
    logger.info("Excel output: %s", excel_path)

    # --- Save processed snapshot and history ---
    save_processed([r.to_dict() for r in scored], label="deduped_scored")
    save_history(scored, run_date=run_date)

    # --- Summary ---
    print("\n" + "=" * 60)
    print("  Run Complete")
    print("=" * 60)
    print(f"  Date:            {run_date}")
    print(f"  Raw records:     {len(all_records)}")
    print(f"  Ignored old:     {ignored_old_or_unknown}")
    print(f"  After dedupe:    {len(deduped)}")
    print(f"  New (vs prev):   {sum(1 for r in scored if not any(r.source_url == p.source_url for p in previous_records))}")
    print(f"  Excel:           {excel_path}")
    print(f"  Errors:          {len(errors)}")
    if errors:
        print("  Error sources:   " + ", ".join({e['source'] for e in errors}))
    print()


def main() -> None:
    args = sys.argv[1:]
    if args:
        roles = prompt_roles_from_args(args)
        if not roles:
            roles = prompt_roles()
    else:
        roles = prompt_roles()

    run(roles)


def _filter_recent_records(
    records: list[JobRecord],
    run_date: date,
    recent_days: int,
) -> list[JobRecord]:
    cutoff = run_date - timedelta(days=recent_days)
    return [
        record
        for record in records
        if record.posted_date is not None and cutoff <= record.posted_date <= run_date
    ]


if __name__ == "__main__":
    main()
