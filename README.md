# Job Scout

A local-first, single-user job search assistant. It uses the role profiles in the adjacent `PROFILE_CV` data model, fetches live jobs from enabled public employer and aggregator feeds, scores role fit with an AI model, and lets you review listings and email drafts before sending anything.

## What is here

- **Search setup:** choose one or more of the 15 CV profiles; set a visible score floor; enable public aggregator feeds and add employer board identifiers.
- **Manual run control:** click Start, follow the job/profile counter, and stop a run. Runs are not scheduled.
- **Live job sources:** public employer feeds for Greenhouse, Lever, and Ashby; open aggregator feeds from Arbeitnow, Remote OK, and Remotive; and profile-driven Brave web search across indexed platforms.
- **AI match and email draft:** local Ollama or the hosted OpenAI API. The model receives the selected profile summary, skills and focus tags plus a fetched job description. It does not receive the full CV file or contact data.
- **Review:** search, filter, shortlist or dismiss matches, open the source listing, edit a generated email, and send it through a connected Gmail account.
- **Gmail:** user OAuth with the `gmail.send` scope. Sending requires an explicit confirmation and click.
- **Persistence:** MongoDB in Compose. The canonical CV file is mounted read-only; the app extracts only role labels, summaries, focus tags, and linked tool names for matching.

## Layer layout

The UI follows the `PROFILE_CV` project’s separation between views, reusable components, and services. The API follows a route → service → adapter/repository division:

```text
frontend/src/
  views/              Results, search setup, email settings
  components/         Job card, progress panel, email editor, navigation
  services/           API client plus profilesService, scraperService, jobResultsService, emailService
  types.ts            Shared UI data contracts

backend/app/
  api/routes/                 Profiles/settings, scraper, jobs, and email endpoints
  services/run_service.py     Manual run orchestration and progress lifecycle
  services/matching_service.py
  services/email_draft_service.py
  services/email_service.py   Draft/send workflow coordination
  integrations/ats/           Employer ATS, public job-feed, and web-search adapters
  integrations/ai_client.py   Model API transport
  integrations/gmail_client.py OAuth and Gmail API transport
  storage.py                  MongoDB document repository functions
backend/requirements.txt      Python API dependencies
```

The `frontend/` and `backend/` directories build and run independently. Frontend feature services call HTTP endpoints; backend route modules validate requests and call a domain service. Services own workflow rules. Provider-specific HTTP and JSON formats stay inside backend `integrations/`; MongoDB document operations stay in backend `storage.py`. This keeps a new ATS provider or mail service from changing the React views.

The API surface is intentionally small. The right-hand column names the React service that calls each endpoint:

| API route | UI API service | Purpose |
| --- | --- | --- |
| `GET /api/profiles`, `GET/PUT /api/settings` | `profilesService.ts` | Read CV roles; save enabled profiles, public job sources, ATS boards, and score floor. |
| `POST /api/runs`, `GET /api/runs/latest`, `POST /api/runs/{id}/stop` | `scraperService.ts` | Start, poll, and stop a bounded manual run. |
| `GET /api/jobs`, `PATCH /api/jobs/{id}/review` | `jobResultsService.ts` | Browse matches and update review status. |
| `POST /api/jobs/{id}/draft`, `POST /api/jobs/{id}/send` | `emailService.ts` | Generate an editable draft, then explicitly send it. |
| `GET /api/mail/status`, `GET /auth/google`, `DELETE /api/mail` | `emailService.ts` | Connect or disconnect Gmail. |

## How a manual search run works

1. You choose profiles and board IDs in Search setup and press **Start search**. The UI calls `POST /api/runs` with a maximum pair count.
2. `RunCoordinator` snapshots the enabled profiles and configured sources, changes the run to `fetching`, and calls each source adapter. Each adapter normalizes provider fields into the same job shape and rejects non-HTTP(S) application links.
3. The coordinator forms job/profile pairs up to the requested cap. For each pair it calls `matching_service`, stores the score/reasons and updates the persisted counter. Duplicate postings are identified by `(source, source_id)`.
4. The UI polls `GET /api/runs/latest` once per second. Stop marks the run as stopping; the worker stops after the current provider or model request finishes. Provider/model failures are reported in the run summary.
5. One run is active at a time in this local single-process version. A process restart marks an interrupted run failed. For a multi-worker production deployment, move this coordinator to a durable queue (for example, PostgreSQL plus a worker) before running multiple API replicas.

Fetching is deterministic API integration, not an AI task. It uses public employer feeds and documented public aggregator feeds rather than browser automation or login-gated scraping.

## Where machine learning fits

There is no custom-trained model in this design. The configurable LLM is used for two tasks that benefit from language understanding: comparing a job description with a selected profile, and drafting an email from those same inputs. Deterministic code handles source retrieval, normalization, URL checks, deduplication, counters, statuses, and sending. The model does not decide whether to apply or send mail, and it must not invent qualifications. You review matches and approve/edit each draft.

Do not use a model to decide whether a posting is real when its employer ATS feed can be fetched directly. For general web search, retain source URLs and metadata and apply deterministic freshness checks; use the model to rank profile fit, not as proof that a job is genuine. Form completion should use explicit field mappings and user-confirmed values; do not let a model invent answers to application questions.

## Run on this computer

Requirements: Docker Engine and Docker Compose.

```bash
cp .env.example .env
```

After copying, replace the placeholder MongoDB password in `.env` and confirm `PROFILE_DATA_FILE`. The default AI provider is Ollama in Docker:

```bash
docker compose up --build -d
docker compose exec ollama ollama pull gemma3:4b
```

The model download is stored in the `ollama_models` volume and survives container rebuilds. ZAWEZO uses this one model for both match scoring and email drafts. To use OpenAI instead, set `AI_PROVIDER=openai` and provide `OPENAI_API_KEY`.

Open <http://localhost:8000>. The React/Nginx container binds to localhost; the API is a separate container on port 8001, and MongoDB stays on the private Compose network. To see service logs or stop them:

```bash
docker compose logs -f frontend backend ollama mongodb
docker compose down
```

For React hot reload while keeping the API and MongoDB in Docker, start Compose, then in another terminal run:

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. Vite proxies API and Google OAuth requests to the backend at port 8001. React code lives under `frontend/src`; the Python API lives under `backend/app`.

The app stores search settings, runs, listings, profile matches, and encrypted Gmail credentials in MongoDB's `mongodb_data` Docker volume. It persists between container rebuilds.

## Secrets and credentials

Real credentials belong in `.env` or a deployment secret manager, never in Python, TypeScript, HTML, or a committed Compose override. `.env` is ignored by Git and excluded from the Docker build context. `.env.example` contains placeholders only. The React bundle receives no OpenAI key, Google client secret, MongoDB URI, or Gmail token; those values stay on the API/database side. For a public server, replace the local MongoDB root account setup with a database-scoped user and provide its URI through the server's secret manager.

## Configure a search

In **Search setup**, select profile roles and add the sources you want. Greenhouse, Lever, and Ashby need a company board slug; for example, `boards.greenhouse.io/acme` is Greenhouse / `acme`. Arbeitnow, Remote OK, and Remotive are public feeds and need no company ID. Brave web search builds a separate query from each selected profile's role label, focus tags, and linked tools, then searches across indexed public pages and returns extracted page text for matching. Configure `BRAVE_SEARCH_API_KEY` in `.env` on the backend before enabling it. A source is checked live only when you start a run.

The app reads public postings through these provider interfaces:

- [Greenhouse Job Board API](https://docs.greenhouse.io/job-board)
- [Lever Postings API](https://hire.lever.co/developer/documentation)
- Ashby public job-board endpoint documented by its [posting API reference](https://developers.ashbyhq.com/docs/public-job-posting-api)
- [Arbeitnow public job-board API](https://www.arbeitnow.com/blog/job-board-api)
- [Remote OK public feeds](https://remoteok.com/faq)
- [Remotive public API](https://remotive.com/remote-jobs/api)
- [Brave Search API](https://api-dashboard.search.brave.com/documentation/services/web-search)

The app checks every enabled source, and Brave search can discover indexed public listing pages across platforms. There is no unrestricted feed covering every job on the internet. Search results include extracted page text when the index has it, but it may be incomplete; every result retains its original URL for review. LinkedIn's job APIs require approved partner access, and some sources require API credentials or agreements, so availability depends on provider access and terms. Feeds can be region-limited or delayed. Each posting retains its source and apply link. Remote OK asks consumers to credit it and link to the original post; Remotive requires source attribution and direct links and says its public feed may be delayed by 24 hours. Review each provider's current access and attribution terms before expanding use.

## AI matching

For the local Docker model, configure:

```dotenv
AI_PROVIDER=ollama
OLLAMA_MODEL=gemma3:4b
OLLAMA_BASE_URL=http://ollama:11434/v1
```

For the hosted API, configure:

```dotenv
AI_PROVIDER=openai
OPENAI_API_KEY=...
OPENAI_MODEL=gpt-4.1-mini
OPENAI_BASE_URL=https://api.openai.com/v1
```

The model scores each fetched job against each enabled profile, from 0–100, and returns short fit reasons. Brave web search runs a separate role-derived query for each selected profile; the other feeds are fetched and then compared against enabled profiles. The chosen score floor hides lower scoring results in the UI; it does not change source data. A match score is a screening aid, not a verified hiring decision. Review the listing and the model's reasons yourself.

The model can see public posting text and the enabled profile's summary/skills/tags. With Ollama, inference runs on this Docker host without an external AI API key. With OpenAI, use the API key for the intended project. Job discovery is not silently represented as AI-checked if scoring fails.

## Gmail setup

Create a Google OAuth **Web application** client in Google Cloud. Add the exact redirect URI:

```text
http://localhost:8000/auth/google/callback
```

Enable Gmail API, then set these variables in `.env`:

```dotenv
GOOGLE_CLIENT_ID=...
GOOGLE_CLIENT_SECRET=...
GOOGLE_REDIRECT_URI=http://localhost:8000/auth/google/callback
TOKEN_ENCRYPTION_KEY=...
```

Generate a Fernet key with Python before first connection:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Restart the container after changing `.env`, then open **Email → Connect Gmail**. The encrypted refresh token is stored in the app database. Keep the encryption key backed up separately; changing or losing it prevents the saved token from being decrypted. The requested scope is `gmail.send`, not inbox access. Google may require consent-screen setup for the OAuth app.

The sender flow is deliberately reviewable: generate the draft, verify/edit recipient, subject and body, then confirm Send. The email can be used for an application only when the employer provides an email address. If the listing uses a web form, Open application takes you to the employer page. This first version does **not** auto-fill or submit browser forms; those forms differ by ATS and may ask questions not supported by the CV data. After submitting there, use **Mark submitted** in the results.

## CV data source

The app reads `PROFILE_CV/public/data/data_context.json` directly through a read-only Docker mount. It does not make a second profile snapshot. At runtime it extracts only:

- profile ID, English label and English summary
- publication/status classification
- focus tags and linked tool names

After editing that source file, reload the Job Scout page. The API reads the mounted JSON directly, so role labels, summaries, and tool changes appear without a rebuild or profile re-import. To use a different path on this computer or server, set `PROFILE_DATA_FILE` in `.env` to that file's host path, then restart the container:

```bash
PROFILE_DATA_FILE=/absolute/path/to/PROFILE_CV/public/data/data_context.json
```

The source file is mounted read-only into the container. Contact details, employment descriptions, claims, and project evidence are not included in AI prompts. Profile data used for matching comes from the current source file, so edits to labels, summaries, focus tags, and linked tool IDs are reflected without a manual import step.

## Moving to a server

React/Nginx, the Python API, and MongoDB run as separate containers; MongoDB uses the `mongodb_data` named volume. Before making the frontend reachable outside this computer:

1. Put it behind an HTTPS reverse proxy and change `GOOGLE_REDIRECT_URI` to the public HTTPS callback.
2. Set `APP_ENV=production` and a strong `APP_PASSWORD`; production startup fails without a password.
3. Keep `.env` and `TOKEN_ENCRYPTION_KEY` out of Git and back up the encryption key separately from the database volume.
4. Limit access to the app; it has one shared password rather than multi-user identity or roles.
5. Back up the `mongodb_data` volume before migrating. Restore the same persistent encryption key with it. Changing `MONGO_INITDB_ROOT_PASSWORD` does not rotate credentials in an already-initialized MongoDB volume.
6. Start a single app worker. Run progress is stored in-process while the task runs; a restart marks an interrupted run failed and requires a new manual start.

For a larger deployment, use a managed MongoDB replica set or an appropriately backed-up MongoDB deployment, and run searches through a persistent worker queue. The current design intentionally does one bounded run at a time in one app process.

## Important limits

- Board identifiers are configured manually; there is no web-wide search engine connector yet.
- The app fetches postings from public employer ATS feeds, not arbitrary web pages.
- Application forms are opened for you, but not automatically populated or submitted.
- There is no automatic schedule, multi-user login, resume attachment, or recruiter email discovery beyond an address present in the fetched job description.
- A failed provider or AI request is reported in the run message; try a new manual run after fixing the cause.
- Respect each provider's terms, request limits, and robots or access rules. Do not add login-gated sources without an authorized integration.
