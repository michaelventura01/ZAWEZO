# Job Scout UI

React/Vite client. This folder contains no API keys or server credentials. It talks to the backend through relative HTTP routes; Nginx proxies `/api/*` and `/auth/*` to the backend container.

## Screen → UI service → API

| UI screen | UI service | Backend endpoint(s) |
| --- | --- | --- |
| Search setup | `src/services/profilesService.ts` | `GET /api/profiles`, `GET/PUT /api/settings` (Greenhouse, Lever, Ashby, SmartRecruiters, Workable, Arbeitnow, Remote OK, Remotive, Jobicy, Himalayas, We Work Remotely, Get on Board) |
| Search progress | `src/services/scraperService.ts` | `POST /api/runs`, `GET /api/runs/latest`, `POST /api/runs/{id}/stop` |
| Match results | `src/services/jobResultsService.ts` | `GET /api/jobs`, `PATCH /api/jobs/{id}/review` |
| Email compose/send | `src/services/emailService.ts` | `POST /api/jobs/{id}/draft`, `POST /api/jobs/{id}/send` |
| Gmail connection | `src/services/emailService.ts` | `GET /api/mail/status`, `GET /auth/google`, `DELETE /api/mail` |

`src/views/` owns each screen, `src/components/` contains reusable UI pieces, and `src/services/` contains the HTTP calls. Search setup can enable public feeds and configure employer board slugs. Views/components never talk to MongoDB or model providers directly. LinkedIn is a manual source because it prohibits unauthorized automated scraping.

For hot reload while API/MongoDB run in Compose:

```bash
npm install
npm run dev
```

Vite runs on port 5173 and proxies API requests to localhost port 8001.
