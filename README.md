# Sri Lanka Job Finder

A daily job aggregation CLI tool for Sri Lankan job seekers. Searches across major job platforms, deduplicates results, scores matches by relevance, and generates a formatted Excel report each day.

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the script

```bash
python run.py
```

You will be prompted to enter job roles:

```
Enter job roles: AI Engineer, Junior AI Engineer, Data Scientist
```

Or pass roles directly as arguments:

```bash
python run.py "AI Engineer, Junior AI Engineer"
```

### 3. Check the output

An Excel file is created in the `output/` folder:

```
output/jobs_2026-04-24.xlsx
```

## Excel Sheets

| Sheet | Description |
|---|---|
| `all_jobs` | All collected records before deduplication |
| `deduped_jobs` | Cleaned and merged results |
| `best_matches` | Top 50 highest-scoring jobs |
| `summary` | Stats by source, role, location |
| `new_vs_previous` | New jobs vs. jobs seen yesterday |
| `errors` | Pages that failed or could not be parsed |

## Configuration

| File | Purpose |
|---|---|
| `config/role_aliases.json` | Role expansion / keyword mapping |
| `config/sources.yaml` | Source URLs, rate limits, scoring weights |

### Adding a new role alias

Edit `config/role_aliases.json`:

```json
{
  "My Role": [
    "My Role",
    "Alternative Title 1",
    "Alternative Title 2"
  ]
}
```

### Enabling / disabling sources

Edit `config/sources.yaml`:

```yaml
sources:
  topjobs:
    enabled: true
  ikman:
    enabled: true
  xpressjobs:
    enabled: false   # enable when ready
```

## Project Structure

```
job_find/
  run.py                    # entry point
  requirements.txt
  config/
    role_aliases.json       # role expansion map
    sources.yaml            # source and scoring config
  src/
    main.py                 # orchestrator
    cli.py                  # user input
    config.py               # config loader
    models.py               # JobRecord data model
    dedupe.py               # deduplication logic
    scoring.py              # relevance scoring
    sources/
      base.py               # abstract source class
      topjobs.py            # TopJobs.lk scraper
      ikman.py              # ikman.lk scraper
      xpressjobs.py         # XpressJobs scraper (Phase 2)
    exporters/
      excel_exporter.py     # Excel report generator
    storage/
      snapshots.py          # raw / processed data snapshots
      history_store.py      # daily history for comparison
    utils/
      text.py               # text cleaning helpers
      dates.py              # date parsing
      logging_utils.py      # logging setup
      role_expansion.py     # role → keyword expansion
  output/                   # daily Excel files
  data/
    raw/                    # raw JSON snapshots
    processed/              # scored+deduped JSON
    history/                # per-day history for comparison
  logs/                     # daily log files
```

## Sources

| Source | Status | Notes |
|---|---|---|
| TopJobs.lk | Phase 1 | Major Sri Lankan job board |
| ikman.lk | Phase 1 | Classifieds with job listings |
| XpressJobs | Phase 2 | Enable in sources.yaml |

## Scoring Model

| Factor | Weight |
|---|---|
| Exact title match | 35 |
| Related title match | 20 |
| Skill overlap | 20 |
| Fresh posting (≤7 days) | 10 |
| Direct apply path | 10 |
| Complete metadata | 5 |

## Automation (Windows Task Scheduler)

To run automatically every day, create a scheduled task:

1. Open Task Scheduler
2. Create Basic Task
3. Set trigger: Daily at your preferred time
4. Action: Start a program
   - Program: `python`
   - Arguments: `C:\Users\Lenovo\Desktop\job_find\run.py "AI Engineer, Junior AI Engineer"`
   - Start in: `C:\Users\Lenovo\Desktop\job_find`
