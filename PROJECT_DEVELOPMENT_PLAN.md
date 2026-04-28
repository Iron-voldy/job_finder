# Sri Lanka Job Finder - Project Development Plan

Date: 2026-04-24

## Project Goal

Build a Python-based daily job aggregation system for Sri Lankan job seekers.

The script should:

- ask the user which job roles to search for
- accept multiple roles separated by commas
- search across major Sri Lankan job platforms
- collect relevant vacancy details
- clean and normalize the data
- remove duplicates
- score the best matches
- generate a new Excel file every day

Example input:

```text
AI Engineer, Junior AI Engineer, Machine Learning Engineer
```

## Main Problem We Are Solving

Finding jobs in Sri Lanka is harder in 2026 because:

- competition is high for entry-level and junior roles
- the same job is posted on multiple websites
- many jobs use different titles for similar work
- job seekers must manually search many websites every day
- application details are often inconsistent across platforms

This project will reduce manual work and create one daily Excel-based job tracker.

## Project Scope

### In Scope

- CLI-based Python script
- comma-separated user input for job roles
- daily scraping / collection from selected job sources
- matching related titles, not only exact keywords
- structured output in Excel
- daily history and snapshot storage
- duplicate detection
- job ranking / relevance scoring

### Out of Scope for Phase 1

- auto-applying to jobs
- sending CVs automatically
- scraping platforms with strong anti-bot restrictions in an unsafe way
- full web dashboard
- AI-generated CV rewriting

## Source Strategy

### Phase 1 Sources

These should be implemented first because they are the most practical for a reliable first version.

1. `topjobs.lk`
2. `ikmanJOBS`

### Phase 2 Sources

These can be added after the core system is stable.

1. `xpress.jobs`
2. employer career pages
3. optional niche Sri Lankan boards

### Restricted / Caution Sources

1. `LinkedIn`

Reason:

- useful for discovery
- but not recommended as a normal scraper target
- better handled later through manual import, saved links, or a user-controlled workflow

## Functional Requirements

When the script runs, it should:

1. ask the user for job roles
2. split the roles by commas
3. trim and normalize the text
4. expand each role into related search keywords
5. query each supported source
6. extract vacancy data
7. normalize all records into one schema
8. deduplicate records
9. score and rank jobs
10. export a dated Excel file
11. save raw data snapshots for debugging and history

## Example User Flow

```text
Enter job roles (comma-separated): AI Engineer, Junior AI Engineer
```

System behavior:

- parse input into a list
- expand search terms
- scrape supported sites
- combine all jobs
- remove duplicates
- generate Excel for the current date

## Search Expansion Logic

The script should not depend only on exact job titles.

Example:

`AI Engineer` may also map to:

- Machine Learning Engineer
- ML Engineer
- LLM Engineer
- Generative AI Engineer
- NLP Engineer
- Data Scientist
- Applied AI Engineer
- MLOps Engineer
- AI Research Engineer

`Junior AI Engineer` may also map to:

- Associate AI Engineer
- Junior ML Engineer
- AI Intern
- Machine Learning Intern
- Junior Data Scientist

This role expansion should be stored in a configurable file so it can be updated without changing core code.

## Target Data Schema

Each collected job should be normalized into the following fields.

| Field | Description |
|---|---|
| `run_date` | Date of the script run |
| `source` | Website name |
| `source_job_id` | Unique job ID from source when available |
| `searched_role` | Original role given by user |
| `matched_keyword` | Actual keyword that matched the vacancy |
| `title` | Job title |
| `company` | Company / employer name |
| `location` | District / city / area |
| `posted_text` | Original posted date text |
| `posted_date` | Parsed date if possible |
| `salary_text` | Raw salary string |
| `job_type` | Full-time / part-time / internship / contract |
| `work_mode` | On-site / hybrid / remote if available |
| `experience_text` | Experience requirement text |
| `description` | Full or partial description |
| `skills` | Extracted skills or keywords |
| `apply_method` | Email / external link / platform apply / phone |
| `apply_email` | Email address if found |
| `apply_url` | Application link |
| `phone_or_whatsapp` | Contact number if visible |
| `source_url` | Original listing URL |
| `scraped_at` | Timestamp |
| `score` | Match score |
| `duplicate_key` | Internal dedupe key |
| `notes` | Parser notes / warnings |

## Excel Output Design

Each day, generate one file such as:

```text
output/jobs_2026-04-24.xlsx
```

Recommended sheets:

1. `all_jobs`
2. `deduped_jobs`
3. `best_matches`
4. `summary`
5. `new_vs_previous`
6. `errors`

### `all_jobs`

- all collected records before deduplication

### `deduped_jobs`

- cleaned and merged results

### `best_matches`

- highest scoring jobs for the selected roles

### `summary`

- total jobs by source
- total jobs by role
- jobs by district
- jobs by category
- jobs with direct email apply
- jobs with external apply links
- jobs with missing descriptions

### `new_vs_previous`

- jobs new today
- jobs seen before
- removed / expired jobs if comparison is possible

### `errors`

- pages that failed
- parse errors
- blocked pages
- missing fields

## Duplicate Detection Strategy

Use a two-layer deduplication method.

### Layer 1: Exact Source Identity

Match using:

- `source`
- `source_job_id`

### Layer 2: Fuzzy Duplicate Matching

If source IDs are missing or different, compare:

- normalized title
- normalized company name
- normalized location

Possible methods:

- lowercase normalization
- punctuation removal
- token sorting
- fuzzy ratio thresholds

## Relevance Scoring Strategy

Every job should get a score so the user can prioritize the most relevant opportunities.

Suggested factors:

- exact title match
- partial title match
- keyword match in description
- skill overlap
- recency of posting
- trusted source weight
- direct application availability
- presence of email or external apply link
- internship / junior suitability if the user asked for junior roles

Example scoring model:

| Factor | Example Weight |
|---|---|
| Exact title match | 35 |
| Related title match | 20 |
| Skill overlap | 20 |
| Fresh posting | 10 |
| Direct apply path | 10 |
| Complete metadata | 5 |

## Technical Architecture

Recommended project structure:

```text
job_find/
  src/
    main.py
    cli.py
    config.py
    models.py
    scoring.py
    dedupe.py
    exporters/
      excel_exporter.py
    storage/
      snapshots.py
      history_store.py
    sources/
      base.py
      topjobs.py
      ikman.py
      xpressjobs.py
    utils/
      text.py
      dates.py
      logging_utils.py
      role_expansion.py
  config/
    role_aliases.json
    sources.yaml
  data/
    raw/
    processed/
    history/
  output/
  logs/
  requirements.txt
  README.md
```

## Recommended Tech Stack

- Python 3.11+
- `requests`
- `beautifulsoup4`
- `pandas`
- `openpyxl`
- `python-dateutil`
- `rapidfuzz`
- `tenacity`
- `playwright` for Phase 2 dynamic sites
- `pydantic` optionally for strict data models

## Module Responsibilities

### `cli.py`

- prompt for user input
- validate comma-separated roles

### `role_expansion.py`

- expand user roles into search aliases

### `sources/*.py`

- source-specific fetching and parsing logic

### `models.py`

- unified job record model

### `dedupe.py`

- duplicate removal rules

### `scoring.py`

- match and ranking logic

### `excel_exporter.py`

- create formatted Excel outputs

### `snapshots.py`

- store raw HTML / parsed JSON for troubleshooting

## Source Connector Design

Each source connector should implement a standard interface.

Example:

```python
class JobSource:
    source_name: str

    def search(self, keywords: list[str]) -> list[dict]:
        ...
```

Each connector should handle:

- URL generation
- pagination
- request retries
- HTML parsing
- field mapping
- failure logging

## Data Quality Rules

Before exporting, clean the data using these rules:

- trim whitespace
- normalize text casing where needed
- preserve original raw values when useful
- parse dates when possible
- standardize empty values as blank or `None`
- separate display values from normalized values
- never lose original source URL

## Logging and Monitoring

The script should produce logs for:

- source started
- page fetched
- records parsed
- parse failures
- blocked pages
- export completed
- comparison with previous day

Log files:

```text
logs/run_2026-04-24.log
```

## Daily Execution Plan

The intended flow for daily automation:

1. run the Python script
2. accept user-defined job roles
3. collect jobs
4. generate Excel
5. save history

Later, for automation:

- use Windows Task Scheduler
- optionally store job roles in a config file for unattended runs

## Error Handling Strategy

The script should fail gracefully.

Examples:

- if one source fails, continue with others
- if a field is missing, keep the record with warnings
- if the Excel export fails, preserve parsed JSON
- if the site structure changes, log the parser failure clearly

## Risks and Constraints

### Technical Risks

- website layout changes
- anti-bot behavior
- JavaScript-heavy pages
- inconsistent metadata between sources

### Legal / Ethical Risks

- some platforms may restrict automated access
- scraping strategy must be source-aware and conservative
- avoid aggressive crawling
- avoid auto-application behavior in Phase 1

## Phase Plan

## Phase 1 - MVP

Deliver a working daily Excel generator using:

- CLI input
- role expansion
- `topjobs.lk`
- `ikmanJOBS`
- normalized schema
- deduplication
- ranking
- Excel export
- logging

## Phase 2 - Dynamic Source Support

Add:

- `xpress.jobs` using Playwright
- better date parsing
- richer skill extraction
- improved duplicate matching

## Phase 3 - Intelligence Layer

Add:

- better skill inference
- role clustering
- company prioritization
- alerting for new matching jobs
- summary analytics by day / week

## Development Milestones

1. Create project structure
2. Build CLI input handler
3. Create shared job data model
4. Implement `topjobs` connector
5. Implement `ikman` connector
6. Add deduplication
7. Add scoring
8. Add Excel export
9. Add history comparison
10. Add logging and packaging

## Testing Plan

### Unit Tests

- role parsing
- role expansion
- score calculation
- duplicate logic
- date normalization

### Integration Tests

- source parser against stored sample HTML
- full pipeline from scrape to Excel

### Manual Validation

- verify 20-30 records from each source
- compare Excel values against source pages
- check duplicate merging accuracy

## Suggested Output Quality Checks

Before considering the MVP complete, verify:

- the script accepts multiple roles correctly
- daily Excel is created successfully
- source URLs are preserved
- duplicates are reduced properly
- role matching finds broader related jobs
- apply method fields are captured when available

## Recommended First Deliverable

The best first deliverable is:

- a Python CLI script
- Phase 1 sources only
- daily Excel export
- role expansion
- dedupe and ranking

This keeps the project practical, stable, and useful from the first version.

## Next Step

After this document, the next implementation task should be:

1. create the project folder structure
2. add dependencies
3. implement the core data model
4. build the first source connector
5. generate the first sample Excel file

