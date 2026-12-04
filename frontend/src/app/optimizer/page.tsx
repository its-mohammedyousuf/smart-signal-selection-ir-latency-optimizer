"use client";

import Link from "next/link";
import { AlertCircle, ArrowRight, FlaskConical, Play } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { ReturnsChart } from "@/components/returns-chart";
import {
  apiRequest,
  type DatasetCollection,
  type Experiment,
  type ExperimentResult,
} from "@/lib/api";
import { formatIc, formatIr, formatPercent } from "@/lib/format";

type Strategy = "top_n" | "best_signal" | "equal_weight";

export default function OptimizerPage() {
  const [strategy, setStrategy] = useState<Strategy>("top_n");
  const [topN, setTopN] = useState(2);
  const [latencyBars, setLatencyBars] = useState(1);
  const [transactionCostBps, setTransactionCostBps] = useState(5);
  const [signalCount, setSignalCount] = useState(4);
  const [experiment, setExperiment] = useState<Experiment | null>(null);
  const [error, setError] = useState("");
  const [running, setRunning] = useState(false);

  useEffect(() => {
    let active = true;
    apiRequest<DatasetCollection>("/datasets")
      .then((response) => {
        const selected = response.datasets.find((dataset) => dataset.is_active);
        if (active && selected) {
          setSignalCount(selected.signals.length);
          setTopN((current) => Math.min(current, selected.signals.length));
        }
      })
      .catch((requestError: unknown) => {
        if (active) {
          setError(requestError instanceof Error ? requestError.message : "Could not load active dataset.");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  async function runSimulation(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setRunning(true);
    try {
      const saved = await apiRequest<Experiment>("/experiments", {
        method: "POST",
        body: JSON.stringify({
          strategy,
          top_n: topN,
          latency_bars: latencyBars,
          transaction_cost_bps: transactionCostBps,
        }),
      });
      setExperiment(saved);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unexpected API error.");
    } finally {
      setRunning(false);
    }
  }

  const result = experiment?.result;
  const chartData = useMemo(() => {
    if (!result) return [];
    let benchmarkEquity = 1;
    return result.timeline.map((point) => {
      benchmarkEquity *= 1 + point.benchmark_return;
      return {
        timestamp: point.timestamp,
        equity: point.equity,
        benchmark: benchmarkEquity,
      };
    });
  }, [result]);

  return (
    <>
      <div className="page-heading">
        <div>
          <p className="eyebrow">OUT-OF-SAMPLE SIMULATION</p>
          <h1 className="page-title">Find what survives execution limits.</h1>
          <p className="page-subtitle">
            Choose a signal-selection rule, model dataset-bar delay and turnover costs, then evaluate on held-out data.
          </p>
        </div>
      </div>

      <div className="dataset-notice">
        <AlertCircle size={15} />
        <span>
          <strong>Model boundary:</strong> delay is measured in active-dataset bars—not milliseconds. Capital
          and exchange-throughput constraints are not part of this simulation yet.
        </span>
      </div>

      <section className="optimizer-layout">
        <article className="panel">
          <div className="panel-heading">
            <div>
              <h2 className="panel-title">Simulation configuration</h2>
              <p className="panel-subtitle">Selection uses training data only</p>
            </div>
            <FlaskConical size={17} color="#6a8cc3" />
          </div>

          <form className="config-form" onSubmit={runSimulation}>
            <label className="form-label">
              Selection strategy
              <select
                className="form-control"
                onChange={(event) => setStrategy(event.target.value as Strategy)}
                value={strategy}
              >
                <option value="top_n">Top N signals by training IC</option>
                <option value="best_signal">Best single signal</option>
                <option value="equal_weight">All signals, equal weight</option>
              </select>
              <span className="form-help">Ranks by mean cross-sectional IC on the training window.</span>
            </label>

            <label className="form-label">
              Number of signals
              <select
                className="form-control"
                disabled={strategy !== "top_n"}
                onChange={(event) => setTopN(Number(event.target.value))}
                value={topN}
              >
                {Array.from({ length: Math.max(signalCount, 1) }, (_, index) => index + 1).map((count) => (
                  <option key={count} value={count}>{count} signal{count > 1 ? "s" : ""}</option>
                ))}
              </select>
              <span className="form-help">Only used by the Top N strategy.</span>
            </label>

            <hr className="form-divider" />

            <label className="form-label">
              Signal latency (dataset bars)
              <input
                className="form-control"
                max={20}
                min={0}
                onChange={(event) => setLatencyBars(Number(event.target.value))}
                type="number"
                value={latencyBars}
              />
              <span className="form-help">A delayed forecast is applied to a later observation in the active dataset.</span>
            </label>

            <label className="form-label">
              Transaction cost (basis points)
              <input
                className="form-control"
                max={100}
                min={0}
                onChange={(event) => setTransactionCostBps(Number(event.target.value))}
                step={0.5}
                type="number"
                value={transactionCostBps}
              />
              <span className="form-help">Applied to one-way portfolio turnover.</span>
            </label>

            {error && <div className="form-error" role="alert">{error}</div>}
            <button className="button-primary" disabled={running} type="submit">
              <Play size={14} /> {running ? "Running simulation…" : "Run and save simulation"}
            </button>
            <span className="form-help">
              The backend saves each successful run to the local experiment history.
            </span>
          </form>
        </article>

        <article className="panel result-panel">
          {!result ? (
            <div className="result-empty">
              <div className="result-empty-icon"><FlaskConical size={21} /></div>
              <strong>Simulation results will appear here</strong>
              <p>Run a configuration to see held-out return, active IR, and the effect of modeled delay and costs.</p>
            </div>
          ) : (
            <SimulationResults result={result} chartData={chartData} experiment={experiment} />
          )}
        </article>
      </section>
    </>
  );
}

function SimulationResults({
  result,
  chartData,
  experiment,
}: {
  result: ExperimentResult;
  chartData: Array<Record<string, string | number>>;
  experiment: Experiment;
}) {
  return (
    <div>
      <div className="panel-heading">
        <div>
          <h2 className="panel-title">Held-out simulation results</h2>
          <p className="panel-subtitle">{result.test_periods} test bars · saved {new Date(experiment.created_at).toLocaleString()}</p>
        </div>
        <Link className="inline-link" href="/experiments">
          History <ArrowRight size={14} />
        </Link>
      </div>

      <div className="result-stats">
        <div className="result-stat"><span>Net test return</span><strong>{formatPercent(result.constrained.net_return)}</strong></div>
        <div className="result-stat"><span>Annualized active IR</span><strong>{formatIr(result.constrained.annualized_ir)}</strong></div>
        <div className="result-stat"><span>IR retained</span><strong>{result.ir_retention_pct === null ? "N/A" : `${result.ir_retention_pct.toFixed(1)}%`}</strong></div>
      </div>

      <p className="form-label">Signals selected using training-window mean IC</p>
      <div className="selected-list">
        {result.selected_signals.map((signal) => (
          <span className="selected-chip" key={signal.signal_id}>
            {signal.name} · IC {formatIc(signal.training_mean_ic)}
          </span>
        ))}
      </div>

      <div className="chart-result-heading">
        <span className="panel-subtitle">Growth of 1 unit · test window</span>
        <span className="mini-label">PORTFOLIO VS BENCHMARK</span>
      </div>
      <ReturnsChart
        data={chartData}
        format="equity"
        series={[
          { key: "equity", label: "Constrained portfolio" },
          { key: "benchmark", label: "Benchmark" },
        ]}
      />

      <div className="comparison-row">
        <span>Unconstrained active IR <strong>{formatIr(result.unconstrained.annualized_ir)}</strong></span>
        <span>Constrained active IR <strong>{formatIr(result.constrained.annualized_ir)}</strong></span>
        <span>Max drawdown <strong>{formatPercent(result.constrained.max_drawdown)}</strong></span>
      </div>
      <p className="simulation-notice">{result.sample_notice}</p>
      <details className="assumptions-details">
        <summary>Simulation assumptions</summary>
        <ul className="assumption-list">
          {result.assumptions.map((assumption) => <li key={assumption}>{assumption}</li>)}
        </ul>
      </details>
    </div>
  );
}
