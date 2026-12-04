"use client";

import Link from "next/link";
import { ArrowRight, FlaskConical, RotateCw, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { ErrorState, LoadingState } from "@/components/load-state";
import { apiRequest, type Experiment } from "@/lib/api";
import { formatDate, formatIr, formatPercent, shortId } from "@/lib/format";

export default function ExperimentsPage() {
  const [experiments, setExperiments] = useState<Experiment[] | null>(null);
  const [error, setError] = useState("");
  const [deletingId, setDeletingId] = useState("");

  const loadExperiments = useCallback(async () => {
    try {
      const response = await apiRequest<Experiment[]>("/experiments");
      setError("");
      setExperiments(response);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unexpected API error.");
    }
  }, []);

  useEffect(() => {
    let active = true;
    apiRequest<Experiment[]>("/experiments")
      .then((response) => {
        if (active) {
          setExperiments(response);
        }
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(
            requestError instanceof Error ? requestError.message : "Unexpected API error.",
          );
        }
      });
    return () => {
      active = false;
    };
  }, []);

  async function deleteExperiment(experiment: Experiment) {
    if (!window.confirm(`Delete experiment ${shortId(experiment.id)}? This cannot be undone.`)) return;
    setDeletingId(experiment.id);
    setError("");
    try {
      await apiRequest<void>(`/experiments/${experiment.id}`, { method: "DELETE" });
      setExperiments((current) => current?.filter((item) => item.id !== experiment.id) ?? []);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Could not delete experiment.");
    } finally {
      setDeletingId("");
    }
  }

  if (error && experiments === null) {
    return <ErrorState message={error} onRetry={() => { setError(""); void loadExperiments(); }} />;
  }
  if (experiments === null) return <LoadingState label="Loading saved experiments…" />;

  return (
    <>
      <div className="page-heading">
        <div>
          <p className="eyebrow">LOCAL SIMULATION HISTORY</p>
          <h1 className="page-title">Saved experiments.</h1>
          <p className="page-subtitle">
            Runs are stored in the local SQLite database and can be revisited or removed.
          </p>
        </div>
        <div className="page-actions">
          <button className="button-secondary" onClick={() => void loadExperiments()} type="button">
            <RotateCw size={14} /> Refresh
          </button>
          <Link className="button-primary" href="/optimizer">
            <FlaskConical size={14} /> New simulation
          </Link>
        </div>
      </div>

      {error && <div className="form-error history-error" role="alert">{error}</div>}

      {experiments.length === 0 ? (
        <section className="panel empty-list">
          <FlaskConical size={25} />
          <p>No saved experiments yet. Run a simulation to create the first record.</p>
          <Link className="inline-link" href="/optimizer">Go to optimizer <ArrowRight size={14} /></Link>
        </section>
      ) : (
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h2 className="panel-title">Experiment runs</h2>
              <p className="panel-subtitle">{experiments.length} saved {experiments.length === 1 ? "run" : "runs"}</p>
            </div>
          </div>
          <div className="table-scroll">
            <table className="data-table experiment-table">
              <thead>
                <tr><th>Experiment</th><th>Created</th><th>Dataset</th><th>Strategy</th><th>Selection</th><th>Delay</th><th>Cost</th><th>Test IR</th><th>Net return</th><th>Action</th></tr>
              </thead>
              <tbody>
                {experiments.map((experiment) => (
                  <tr key={experiment.id}>
                    <td><span className="experiment-id">{shortId(experiment.id)}</span></td>
                    <td>{formatDate(experiment.created_at)}</td>
                    <td>{experiment.configuration.dataset_name ?? "Legacy sample"}</td>
                    <td>{experiment.configuration.strategy.replaceAll("_", " ")}</td>
                    <td>{experiment.result.selected_signals.length} signal{experiment.result.selected_signals.length === 1 ? "" : "s"}</td>
                    <td>{experiment.configuration.latency_bars} bar{experiment.configuration.latency_bars === 1 ? "" : "s"}</td>
                    <td>{experiment.configuration.transaction_cost_bps} bps</td>
                    <td>{formatIr(experiment.result.constrained.annualized_ir)}</td>
                    <td>{formatPercent(experiment.result.constrained.net_return)}</td>
                    <td>
                      <button
                        aria-label={`Delete experiment ${shortId(experiment.id)}`}
                        className="icon-button delete-button"
                        disabled={deletingId === experiment.id}
                        onClick={() => void deleteExperiment(experiment)}
                        title="Delete experiment"
                        type="button"
                      >
                        <Trash2 size={15} />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="experiment-list">
            {experiments.map((experiment) => (
              <details className="experiment-detail" key={experiment.id}>
                <summary>
                  <span>{shortId(experiment.id)} · {formatDate(experiment.created_at)}</span>
                  <span>IR {formatIr(experiment.result.constrained.annualized_ir)}</span>
                </summary>
                <div className="experiment-detail-body">
                  <div className="selected-list">
                    {experiment.result.selected_signals.map((signal) => (
                      <span className="selected-chip" key={signal.signal_id}>{signal.name}</span>
                    ))}
                  </div>
                  <p className="form-help">Dataset: {experiment.configuration.dataset_name ?? "Legacy sample"}</p>
                  <p className="form-help">{experiment.result.sample_notice}</p>
                </div>
              </details>
            ))}
          </div>
        </section>
      )}
    </>
  );
}
