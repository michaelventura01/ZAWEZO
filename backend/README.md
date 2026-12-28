# Job Scout API

FastAPI backend. Routes validate HTTP requests; services implement workflows; integrations talk to external providers; `storage.py` owns MongoDB document operations.

## API route → service → integration/storage

| API routes | Service | External adapter and data store |
| --- | --- | --- |
| `api/routes/profiles.py` | Settings validation and profile selection | `storage.py`, live `PROFILE_CV/public/data/data_context.json` |
| `api/routes/scraper.py` | `services/run_service.py` | `integrations/ats/*` (Greenhouse, Lever, Ashby, Arbeitnow, Remote OK, Remotive, Brave web search), `services/matching_service.py`, `integrations/ai_client.py`, `storage.py` |
| `api/routes/jobs.py` | Job result/review operations | `storage.py` |
| `api/routes/email.py` | `services/email_service.py`, `services/email_draft_service.py` | `integrations/ai_client.py`, `integrations/gmail_client.py`, `storage.py` |

## Search lifecycle

1. `POST /api/runs` creates a MongoDB run document and starts one bounded in-process `RunCoordinator`.
2. The coordinator calls one adapter per configured source. Employer ATS adapters read public company boards; aggregator adapters read documented public feeds. Each normalizes provider-specific fields into the shared job shape.
3. Matching service sends a minimized profile and the job text to the configured model, records the score/reasons, and increments the run counters.
4. The UI polls the persisted run document and can request a stop. The current model/HTTP request is allowed to finish before stop takes effect.

The model does not scrape, verify source authenticity, or submit applications. Matching and draft prompts are its only jobs. Gmail sending requires an explicit UI action.

Integrated sources are Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Arbeitnow, Remote OK, Remotive, Jobicy, Himalayas, We Work Remotely, and Get on Board. Jobicy is queried for LATAM-eligible and worldwide roles; Get on Board searches Latin American tech listings. Himalayas results are queried per selected role and limited to worldwide-friendly postings; expired listings are removed. Get on Board results are removed after 24 hours and applications go through Get on Board. Source links are shown on each match. LinkedIn is not scraped because LinkedIn prohibits unauthorized automated scraping. There is no unrestricted feed covering the entire internet. Some job sites require approved API credentials, paid plans, partner agreements, regional keys, or attribution. Add employer board slugs only for public career boards; do not scrape login-gated pages or bypass access controls.

## Secret handling

`OPENAI_API_KEY`, Google OAuth credentials, `MONGODB_URI`, `APP_PASSWORD`, and `TOKEN_ENCRYPTION_KEY` are read from backend environment variables. Do not place real values in Python, frontend source, or committed files. Gmail refresh tokens are encrypted before being stored in MongoDB.
