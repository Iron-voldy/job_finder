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

## Send Job Application Email

Use `apply.py` when you have a company email address. It supports two application types:

```text
Application for AI Engineer Role - Hasindu Wanninayake
Application for Software Engineer Role - Hasindu Wanninayake
```

First set your SMTP login. For Gmail, use an app password, not your normal Gmail password:

```powershell
$env:SMTP_USER="hasindutwm@gmail.com"
$env:SMTP_PASSWORD="your-gmail-app-password"
```

Preview without sending:

```bash
python apply.py careers@example.com --role ai --dry-run
python apply.py careers@example.com --role software --dry-run
```

Send for real:

```bash
python apply.py careers@example.com --role ai
python apply.py careers@example.com --role software
```

If you do not pass `--role`, the script asks you to choose `AI Engineer` or `Software Engineer`. It attaches `CV_Hasindu_Wanninayake.pdf` automatically and records sent applications in `data/applications_sent.csv`.

## Excel Sheets

Only jobs posted within the last 7 days are exported. Older jobs and jobs with no detectable posted date are ignored so the report stays focused on current opportunities.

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
  jobseeker:
    enabled: true
  whatsapp_exports:
    enabled: true
  xpressjobs:
    enabled: false   # enable when ready
```

### WhatsApp job channel imports

WhatsApp Channels and groups normally do not expose message history to a public scraper. This project supports them through local text imports:

1. Join or follow the channel/group in WhatsApp.
2. Copy useful job posts, or export a chat where export is available.
3. Save the text as a `.txt` file in `data/whatsapp/`.
4. Run `python run.py` as usual.

The Jobs & Interns channel URL is already stored in `config/sources.yaml` under `sources.whatsapp_exports.channel_url`.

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
      jobseeker.py           # Jobseeker.lk scraper
      whatsapp_exports.py    # Local WhatsApp text import parser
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
| Jobseeker.lk | Active | Public WordPress vacancy pages, including IT / internship / remote categories |
| WhatsApp exports | Active | Reads copied/exported `.txt` job posts from `data/whatsapp/` |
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
| Work from home / remote priority | 40 |
| Hybrid priority | 30 |
| Near Malabe/Kaduwela/Battaramulla/Kadawatha priority | 25 |
| Company review rating priority | up to 15 |

Personal priority settings live under `scoring.priority` in `config/sources.yaml`.
Company reviews are optional manual ratings from `0` to `5`:

```yaml
scoring:
  priority:
    company_reviews:
      "Example Pvt Ltd": 4.2
```

## Automation (Windows Task Scheduler)

To run automatically every day, create a scheduled task:

1. Open Task Scheduler
2. Create Basic Task
3. Set trigger: Daily at your preferred time
4. Action: Start a program
   - Program: `python`
   - Arguments: `C:\Users\Lenovo\Desktop\job_find\run.py "AI Engineer, Junior AI Engineer"`
   - Start in: `C:\Users\Lenovo\Desktop\job_find`
