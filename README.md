# IR-Latency Optimizer

A research and simulation platform for evaluating predictive signals under execution friction. It is a decision-support demo, not a live trading or order-submission system.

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
- `backend/app/` contains FastAPI endpoints, CSV normalization, signal metrics, simulation logic, and SQLite storage for datasets and experiments.
- `backend/app/fixtures/uci_dow_jones_index.data` is the attributed UCI Dow Jones weekly OHLCV reference data; see its fixture README for provenance and license.
- `backend/tests/` contains data-processing and metric unit tests plus API integration tests.
- Datasets and successful experiment runs are stored in `backend/data/experiments.sqlite3`. This generated database is excluded from Git.

## Data workflow

The platform starts with the **UCI Dow Jones Index** weekly data (2011, UCI DOI
[10.24432/C5788V](https://doi.org/10.24432/C5788V), CC BY 4.0) and also includes
a reproducible synthetic daily dataset. The UCI file has weekly OHLCV observations.
The backend derives one-period momentum, four-period trend, one-period reversal,
and next-observation returns from closing prices; it does not create sentiment
data. Metrics and simulations use whichever dataset is active.

On **Sample data**, upload either:

- **OHLCV CSV:** `date` (or `timestamp`), `asset` (or `stock`, `symbol`, or
  `ticker`), `open`, `high`, `low`, `close`, and `volume`. The application derives
  the forecasts and forward returns.
- **Signal-panel CSV:** `timestamp`, `asset`, `forward_return`,
  `benchmark_return`, and at least one numeric forecast column. Returns must be
  decimal fractions (`0.01` means 1%).

Uploads are limited to 5 MB, 50,000 rows, and 36 columns; at most 10 uploaded
datasets are retained at once. A validated upload is saved to SQLite and becomes
active for Overview, Signal Evaluation, and Optimizer. You can switch between
saved datasets or delete uploaded datasets on the Sample data page. The API does
not connect to FTP/SFTP servers. GitHub auto-deployment
deploys application code; it does not repeatedly ingest market data.

## Free demo deployment

The frontend and API are separate services. The repository includes `render.yaml` for the FastAPI backend; the Next.js frontend can be imported from the `frontend/` directory on Vercel.

1. In Render, create a Blueprint from this repository and deploy the `ir-latency-optimizer-api` free web service.
2. In Vercel, import this repository and set the project root directory to `frontend/`.
3. Set Vercel's `NEXT_PUBLIC_API_BASE_URL` environment variable to the Render service URL, without a trailing slash, then deploy the frontend.
4. Copy the deployed Vercel origin (for example, `https://your-project.vercel.app`) into the Render service's `FRONTEND_ORIGINS` environment variable, then redeploy the API.
5. Check the API at `<Render service URL>/api/v1/health`, then open the Vercel deployment.

Free Render web services can sleep when idle and have an ephemeral filesystem. This demo stores datasets and experiments in local SQLite, so uploads and saved runs can be lost when the service restarts or redeploys. Built-in data is restored on startup. The app has no authentication: visitors share uploaded datasets and experiment history, and can activate or delete uploaded datasets. Only upload data you have the right to share publicly. These hosting tiers are intended for demos, not production.

## Current working features

- Overview and signal evaluation on the active built-in or uploaded dataset.
- Signal evaluation with cross-sectional IC, Rank IC, ICIR, hit ratio, turnover, and sample portfolio IR.
- Attributed weekly market OHLCV reference data, synthetic demonstration data, and validated uploads in either OHLCV or signal-panel format.
- Dataset preview, download, activation, and deletion for uploaded data.
- Top-N, best-signal, and equal-weight held-out simulations with dataset-bar latency and turnover costs.
- Local SQLite storage, history, and deletion for successful experiments.
- Research notes explaining metrics, assumptions, and current model boundaries.

The UCI reference observations are historical, not current prices; the other built-in panel is synthetic. Annualized statistics use the dataset's inferred cadence (252 daily or 52 weekly periods in the included samples). Latency is expressed in dataset bars, not milliseconds. Capital and exchange-throughput constraints, authentication, and live execution are not implemented.

The simulation treats the initial portfolio as cash, so the first allocation incurs one-way turnover and configured transaction costs.
