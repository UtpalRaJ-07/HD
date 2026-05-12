# Code Review TODO

## P0 - Fix first

- [ ] Prevent monitor start race in tebs_backend.py (double-start can spawn multiple monitor threads).
  - Move running=True assignment into start() before thread start, guarded by a lock.
  - Keep _run() from resetting running at startup.
  - Add a quick regression test (or script) that calls /api/monitor/start twice quickly and verifies only one worker thread starts.

- [ ] Restrict backend API exposure.
  - Current CORS uses allow_origins=["*"]. Narrow to trusted origins.
  - Add lightweight auth (API key or local-only token) for write endpoints:
    - /api/monitor/start, /api/monitor/stop
    - /api/recordings/{filename} delete
    - /api/cloud/upload/{session_name}

## P1 - High value reliability

- [ ] Add frontend WebSocket reconnect with backoff in tebs_ui/src/App.jsx.
  - Reconnect after disconnect/error.
  - Show reconnecting state in UI.

- [ ] Return backend error details to UI logs.
  - In App.jsx post()/fetch wrappers, parse JSON error detail when available.
  - Log useful message instead of only HTTP status code.

- [ ] Avoid full UI rebuild on every native app launch (tebs_windows_app.py).
  - Skip npm build if dist is fresh or provide dev/prod switch.
  - Handle offline startup better when node_modules already exists.

## P2 - UI / maintainability

- [ ] Fix CSS typo in tebs_ui/src/styles.css.
  - .brand-lockup is referenced in media query but the app uses .brand-chip.

- [ ] Add API base URL configurability in frontend.
  - Replace hardcoded 127.0.0.1 URLs with env-driven VITE_API_BASE and derived ws URL.

- [ ] Add minimal backend tests for endpoint auth and recording lifecycle.

## Review workflow (repeat for each PR)

- [ ] Verify start/stop/recording flows manually.
- [ ] Verify cloud upload flow with a known test endpoint.
- [ ] Confirm no unauthorized cross-origin control is possible.
- [ ] Check mobile layout at <=1080px and <=680px breakpoints.
- [ ] Run lint/type checks for UI and Python static checks.
