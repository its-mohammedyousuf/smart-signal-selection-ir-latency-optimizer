# IR-Latency Optimizer

A research and simulation platform for evaluating predictive signals under execution friction. This is a local decision-support demo, not a live trading or order-submission system.

## Run locally (Windows PowerShell)

Open two terminals from the project folder.

### Backend API

```powershell
Set-Location backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`; interactive API documentation is at `http://127.0.0.1:8000/docs`.

### Frontend

```powershell
Set-Location frontend
npm install
npm run dev
```

Open `http://localhost:3000`. The frontend uses `http://127.0.0.1:8000` by default. To override it, set `NEXT_PUBLIC_API_BASE_URL` before starting Next.js.

## Verify

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

```powershell
Set-Location frontend
npm run lint
npx tsc --noEmit
npm run build
```

## Architecture

- `frontend/` contains the Next.js and TypeScript user interface. It calls the backend API at `http://127.0.0.1:8000` by default; configure `NEXT_PUBLIC_API_BASE_URL` to use another API address.
- `backend/app/` contains the FastAPI endpoints, deterministic sample data, signal metrics, simulation logic, and SQLite experiment storage.
- `backend/tests/` contains metric unit tests and API integration tests.
- Successful experiment runs are stored locally in `backend/data/experiments.sqlite3`. This generated database is excluded from Git.

## Free demo deployment

The frontend and API are separate services. The repository includes `render.yaml` for the FastAPI backend; the Next.js frontend can be imported from the `frontend/` directory on Vercel.

1. In Render, create a Blueprint from this repository and deploy the `ir-latency-optimizer-api` free web service.
2. In Vercel, import this repository and set the project root directory to `frontend/`.
3. Set Vercel's `NEXT_PUBLIC_API_BASE_URL` environment variable to the Render service URL, without a trailing slash, then deploy the frontend.
4. Copy the deployed Vercel origin (for example, `https://your-project.vercel.app`) into the Render service's `FRONTEND_ORIGINS` environment variable, then redeploy the API.
5. Check the API at `<Render service URL>/api/v1/health`, then open the Vercel deployment.

Free Render web services can sleep when idle and have an ephemeral filesystem. This demo stores experiments in local SQLite, so saved runs can be lost when the service sleeps, restarts, or redeploys. The app has no authentication; anyone with the public URL can run simulations and access the experiment endpoints. These hosting tiers are intended for demos, not production.

## Current working features

- Overview of the deterministic synthetic sample panel.
- Signal evaluation with cross-sectional IC, Rank IC, ICIR, hit ratio, turnover, and sample portfolio IR.
- Downloadable sample CSV with a documented schema.
- Top-N, best-signal, and equal-weight held-out simulations with configurable daily-bar latency and turnover costs.
- Local SQLite storage, history, and deletion for successful experiments.
- Research notes explaining metrics, assumptions, and current model boundaries.

All current market observations and forecasts are synthetic. Latency is expressed in daily bars, not milliseconds. Capital and exchange-throughput constraints, user CSV ingestion, authentication, and live execution are not implemented yet.

The simulation treats the initial portfolio as cash, so the first allocation incurs one-way turnover and configured transaction costs.
