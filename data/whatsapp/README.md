# WhatsApp Job Imports

Put exported or copied WhatsApp job messages in this folder as `.txt` files.

The finder will read every `.txt` file here, detect job-like messages, match them
against your requested roles, and include them in the Excel report under the
`whatsapp_exports` source.

Example file names:

```text
jobs-and-interns-export.txt
forwarded-vacancies.txt
```

The configured Jobs & Interns channel link is stored in `config/sources.yaml`.
