"use client";

import {
  ArrowDownToLine,
  CheckCircle2,
  Database,
  FileSpreadsheet,
  ShieldAlert,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { ErrorState, LoadingState } from "@/components/load-state";
import {
  apiRequest,
  apiUrl,
  type DatasetCollection,
  type DatasetDetail,
  type DatasetInfo,
} from "@/lib/api";

const coreColumns: Record<string, string> = {
  timestamp: "Observation date; date is also accepted.",
  asset: "Asset or ticker identifier.",
  forward_return: "Next-period return as a decimal fraction (signal-panel files only).",
  benchmark_return: "Benchmark return as a decimal fraction (signal-panel files only).",
};

function messageFrom(error: unknown): string {
  return error instanceof Error ? error.message : "Unexpected API error.";
}

export default function SampleDataPage() {
  const [collection, setCollection] = useState<DatasetCollection | null>(null);
  const [activeDataset, setActiveDataset] = useState<DatasetDetail | null>(null);
  const [loadError, setLoadError] = useState("");
  const [actionError, setActionError] = useState("");
  const [success, setSuccess] = useState("");
  const [name, setName] = useState("");
  const [format, setFormat] = useState<"signal_panel" | "ohlcv">("ohlcv");
  const [file, setFile] = useState<File | null>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const [busyDatasetId, setBusyDatasetId] = useState("");

  const loadDatasets = useCallback(async () => {
    const response = await apiRequest<DatasetCollection>("/datasets");
    setCollection(response);
    if (response.active_dataset_id) {
      setActiveDataset(
        await apiRequest<DatasetDetail>(`/datasets/${response.active_dataset_id}`),
      );
    } else {
      setActiveDataset(null);
    }
    setLoadError("");
  }, []);

  useEffect(() => {
    let active = true;
    apiRequest<DatasetCollection>("/datasets")
      .then(async (response) => ({
        response,
        detail: response.active_dataset_id
          ? await apiRequest<DatasetDetail>(`/datasets/${response.active_dataset_id}`)
          : null,
      }))
      .then(({ response, detail }) => {
        if (active) {
          setCollection(response);
          setActiveDataset(detail);
        }
      })
      .catch((requestError: unknown) => {
        if (active) setLoadError(messageFrom(requestError));
      });
    return () => {
      active = false;
    };
  }, []);

  async function submitUpload(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setActionError("");
    setSuccess("");
    if (!file) {
      setActionError("Choose a CSV file to upload.");
      return;
    }
    if (!name.trim()) {
      setActionError("Enter a name for this dataset.");
      return;
    }

    setUploading(true);
    try {
      const query = new URLSearchParams({ name: name.trim(), format });
      await apiRequest<DatasetInfo>(`/datasets?${query.toString()}`, {
        method: "POST",
        headers: { "Content-Type": "text/csv" },
        body: await file.text(),
      });
      setName("");
      setFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      await loadDatasets();
      setSuccess("Dataset uploaded, validated, and selected for the dashboard and simulations.");
    } catch (requestError) {
      setActionError(messageFrom(requestError));
    } finally {
      setUploading(false);
    }
  }

  async function selectDataset(dataset: DatasetInfo) {
    setActionError("");
    setSuccess("");
    setBusyDatasetId(dataset.id);
    try {
      await apiRequest<DatasetInfo>(`/datasets/${dataset.id}/activate`, { method: "POST" });
      await loadDatasets();
      setSuccess(`${dataset.name} is now active for overview, evaluation, and simulations.`);
    } catch (requestError) {
      setActionError(messageFrom(requestError));
    } finally {
      setBusyDatasetId("");
    }
  }

  async function removeDataset(dataset: DatasetInfo) {
    if (dataset.is_builtin) return;
    const confirmed = window.confirm(
      `Delete "${dataset.name}" from the shared demo? This affects every visitor.`,
    );
    if (!confirmed) return;

    setActionError("");
    setSuccess("");
    setBusyDatasetId(dataset.id);
    try {
      await apiRequest<void>(`/datasets/${dataset.id}`, { method: "DELETE" });
      await loadDatasets();
      setSuccess("Uploaded dataset deleted.");
    } catch (requestError) {
      setActionError(messageFrom(requestError));
    } finally {
      setBusyDatasetId("");
    }
  }

  if (loadError && !collection) {
    return <ErrorState message={loadError} onRetry={() => { setLoadError(""); void loadDatasets().catch((error: unknown) => setLoadError(messageFrom(error))); }} />;
  }
  if (!collection) return <LoadingState label="Loading available datasets…" />;
  if (!activeDataset) {
    return (
      <ErrorState
        message="The API has no active dataset. Restore a built-in dataset before using the workspace."
        onRetry={() => { void loadDatasets().catch((error: unknown) => setLoadError(messageFrom(error))); }}
      />
    );
  }

  const previewColumns = Object.keys(activeDataset.preview[0] ?? {});

  return (
    <>
      <div className="page-heading">
        <div>
          <p className="eyebrow">DATA WORKSPACE</p>
          <h1 className="page-title">Choose, inspect, or upload a dataset.</h1>
          <p className="page-subtitle">
            Historical OHLCV data and validated CSV uploads feed the same signal-evaluation and simulation workflow.
          </p>
        </div>
        <a
          className="button-primary"
          href={apiUrl(`/datasets/${activeDataset.id}/csv`)}
          download
        >
          <ArrowDownToLine size={15} /> Download active panel
        </a>
      </div>

      <div className="dataset-notice">
        <ShieldAlert size={15} />
        <span>
          <strong>Public research demo:</strong> uploads are shared with all visitors and may be
          changed or deleted by them. Only upload data you have rights to share. Render Free uses
          ephemeral storage, so uploaded datasets may be lost after a restart or redeploy.
        </span>
      </div>

      {(actionError || success || loadError) && (
        <div className={actionError || loadError ? "form-error dataset-feedback" : "form-success dataset-feedback"} role={actionError || loadError ? "alert" : "status"}>
          {actionError || loadError || success}
        </div>
      )}

      <section className="data-summary-grid">
        <article className="panel data-summary-card">
          <div className="data-summary-icon"><Database size={18} /></div>
          <span>Active dataset periods</span>
          <strong>{activeDataset.periods.toLocaleString()}</strong>
          <small>{activeDataset.periods_per_year} periods per year for annualized metrics</small>
        </article>
        <article className="panel data-summary-card">
          <div className="data-summary-icon"><FileSpreadsheet size={18} /></div>
          <span>Assets and records</span>
          <strong>{activeDataset.assets.length} / {activeDataset.rows.toLocaleString()}</strong>
          <small>{activeDataset.assets.join(", ")}</small>
        </article>
        <article className="panel data-summary-card">
          <div className="data-summary-icon"><Database size={18} /></div>
          <span>Signals generated or supplied</span>
          <strong>{activeDataset.signals.length}</strong>
          <small>{activeDataset.signals.map((signal) => signal.name).join(", ")}</small>
        </article>
      </section>

      <section className="panel dataset-source-panel">
        <div className="panel-heading">
          <div>
            <h2 className="panel-title">Active dataset: {activeDataset.name}</h2>
            <p className="panel-subtitle">{activeDataset.description}</p>
          </div>
          <span className="file-format-badge">{activeDataset.format.replace("_", " ").toUpperCase()}</span>
        </div>
        <p className="dataset-attribution">
          <strong>Source:</strong>{" "}
          {activeDataset.source_url ? (
            <a href={activeDataset.source_url} rel="noreferrer" target="_blank">{activeDataset.source}</a>
          ) : activeDataset.source}
          {" · "}<strong>License:</strong> {activeDataset.license}
        </p>
        <div className="table-scroll">
          <table className="data-table schema-table">
            <thead><tr><th>Column</th><th>Meaning</th><th>Type</th></tr></thead>
            <tbody>
              {previewColumns.map((column) => (
                <tr key={column}>
                  <td><code>{column}</code></td>
                  <td>
                    {coreColumns[column]
                      ?? activeDataset.signals.find((signal) => signal.signal_id === column)?.name
                      ?? "Derived or supplied numeric forecast."}
                  </td>
                  <td>{column === "timestamp" || column === "asset" ? "text / date" : "decimal"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="panel-heading dataset-preview-heading">
          <div>
            <h3 className="panel-title">First rows of the normalized signal panel</h3>
            <p className="panel-subtitle">Forward returns and forecasts used by the current analysis.</p>
          </div>
        </div>
        <div className="table-scroll">
          <table className="data-table">
            <thead><tr>{previewColumns.map((column) => <th key={column}>{column}</th>)}</tr></thead>
            <tbody>
              {activeDataset.preview.map((row, index) => (
                <tr key={`${String(row.timestamp)}-${String(row.asset)}-${index}`}>
                  {previewColumns.map((column) => {
                    const value = row[column];
                    return (
                      <td key={column}>
                        {typeof value === "number"
                          ? value.toLocaleString(undefined, { maximumFractionDigits: 6 })
                          : value}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel dataset-list-panel">
        <div className="panel-heading">
          <div>
            <h2 className="panel-title">Available datasets</h2>
            <p className="panel-subtitle">Switching the active dataset changes all future metrics and simulation inputs.</p>
          </div>
        </div>
        <div className="dataset-list">
          {collection.datasets.map((dataset) => (
            <article className="dataset-list-item" key={dataset.id}>
              <div className="dataset-list-copy">
                <div className="dataset-list-title">
                  <strong>{dataset.name}</strong>
                  {dataset.is_active && <span className="dataset-active-badge"><CheckCircle2 size={12} /> Active</span>}
                  {dataset.is_builtin && <span className="file-format-badge">Built-in</span>}
                </div>
                <p>{dataset.periods} periods · {dataset.assets.length} assets · {dataset.signals.length} signals · {dataset.source}</p>
              </div>
              <div className="dataset-list-actions">
                {!dataset.is_active && (
                  <button
                    className="button-secondary"
                    disabled={busyDatasetId === dataset.id}
                    onClick={() => void selectDataset(dataset)}
                    type="button"
                  >
                    {busyDatasetId === dataset.id ? "Selecting…" : "Use dataset"}
                  </button>
                )}
                {!dataset.is_builtin && (
                  <button
                    aria-label={`Delete ${dataset.name}`}
                    className="button-secondary button-danger"
                    disabled={busyDatasetId === dataset.id}
                    onClick={() => void removeDataset(dataset)}
                    type="button"
                  >
                    <Trash2 size={14} /> Delete
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
      </section>

      <section className="panel dataset-upload-panel">
        <div className="panel-heading">
          <div>
            <h2 className="panel-title">Upload another dataset</h2>
            <p className="panel-subtitle">CSV only · maximum 5 MB, 50,000 rows, 36 columns, and 10 stored uploads.</p>
          </div>
          <UploadCloud size={18} color="#6a8cc3" />
        </div>
        <form className="dataset-upload-form" onSubmit={(event) => void submitUpload(event)}>
          <label className="form-label">
            Dataset name
            <input
              className="form-control"
              maxLength={80}
              onChange={(event) => setName(event.target.value)}
              placeholder="e.g. My weekly signals"
              required
              value={name}
            />
          </label>
          <label className="form-label">
            CSV type
            <select
              className="form-control"
              onChange={(event) => setFormat(event.target.value as "signal_panel" | "ohlcv")}
              value={format}
            >
              <option value="ohlcv">OHLCV price data</option>
              <option value="signal_panel">Signal panel with forecasts</option>
            </select>
          </label>
          <label className="form-label dataset-file-label">
            CSV file
            <input
              accept=".csv,text/csv"
              className="form-control"
              onChange={(event) => setFile(event.target.files?.[0] ?? null)}
              ref={fileInputRef}
              required
              type="file"
            />
          </label>
          <button className="button-primary" disabled={uploading || !file} type="submit">
            <UploadCloud size={15} /> {uploading ? "Validating and uploading…" : "Upload and activate"}
          </button>
        </form>
        <div className="dataset-format-help">
          {format === "ohlcv" ? (
            <p><strong>OHLCV headers:</strong> date/timestamp, stock/symbol/asset, open, high, low, close, volume. The backend derives momentum, trend, reversal, and next-observation returns from close prices; it does not invent sentiment.</p>
          ) : (
            <p><strong>Signal-panel headers:</strong> timestamp, asset, forward_return, benchmark_return, plus one or more numeric forecast columns. Return values must be decimal fractions (for example, 0.01 means 1%).</p>
          )}
        </div>
      </section>
    </>
  );
}
