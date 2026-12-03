"use client";

import Link from "next/link";
import {
  Activity,
  ArrowUpRight,
  BarChart3,
  Clock3,
  Database,
  FlaskConical,
  Plus,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { ErrorState, LoadingState } from "@/components/load-state";
import { ReturnsChart } from "@/components/returns-chart";
import { StatCard } from "@/components/stat-card";
import { apiRequest, type Overview } from "@/lib/api";
import { formatIc, formatIr, formatPercent } from "@/lib/format";

const signalColors = ["#3975e8", "#12a581", "#9a6be8", "#ef9f45"];

export default function OverviewPage() {
  const [data, setData] = useState<Overview | null>(null);
  const [error, setError] = useState("");

  const loadOverview = useCallback(async () => {
    try {
      const overview = await apiRequest<Overview>("/overview");
      setError("");
      setData(overview);
    } catch (requestError) {
      setError(
        requestError instanceof Error ? requestError.message : "Unexpected API error.",
      );
    }
  }, []);

  useEffect(() => {
    let active = true;
    apiRequest<Overview>("/overview")
      .then((overview) => {
        if (active) {
          setData(overview);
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

  if (error) {
    return <ErrorState message={error} onRetry={() => { setError(""); void loadOverview(); }} />;
  }
  if (!data) return <LoadingState />;

  const meanIc =
    data.signals.reduce((total, signal) => total + signal.mean_ic, 0) /
    Math.max(data.signals.length, 1);
  const bestSignal = [...data.signals].sort(
    (left, right) =>
      (right.simulated_ir ?? -Infinity) - (left.simulated_ir ?? -Infinity),
  )[0];
  const chartSignals = [...data.signals]
    .sort((left, right) => (right.mean_ic ?? 0) - (left.mean_ic ?? 0))
    .slice(0, 3);

  return (
    <>
      <div className="page-heading">
        <div>
          <p className="eyebrow">LOCAL RESEARCH WORKSPACE</p>
          <h1 className="page-title">Signal performance, in context.</h1>
          <p className="page-subtitle">
            Evaluate predictive signals before delay, costs, and capacity limits dilute their value.
          </p>
        </div>
        <div className="page-actions">
          <Link className="button-primary" href="/optimizer">
            <Plus size={15} /> New simulation
          </Link>
        </div>
      </div>

      <div className="dataset-notice">
        <Activity size={15} />
        <span>
          <strong>Sample environment:</strong> {data.sample_notice} Results are calculated by the
          Python API and are not live market data.
        </span>
      </div>

      <section className="stat-grid" aria-label="Sample dataset summary">
        <StatCard
          label="Signals evaluated"
          value={String(data.signals.length)}
          detail="Deterministic sample signals"
          icon={Activity}
          tone="blue"
        />
        <StatCard
          label="Mean cross-sectional IC"
          value={formatIc(meanIc)}
          detail="Average Pearson IC across sample signals"
          icon={BarChart3}
          tone="green"
        />
        <StatCard
          label="Best sample IR"
          value={formatIr(bestSignal?.simulated_ir ?? null)}
          detail={bestSignal?.name ?? "No valid signal"}
          icon={FlaskConical}
          tone="violet"
        />
        <StatCard
          label="Sample observations"
          value={data.periods.toLocaleString()}
          detail={`${data.assets.length} synthetic assets · daily bars`}
          icon={Database}
          tone="amber"
        />
      </section>

      <section className="dashboard-grid">
        <article className="panel chart-panel">
          <div className="panel-heading">
            <div>
              <h2 className="panel-title">Daily sample portfolio returns</h2>
              <p className="panel-subtitle">Market-neutral portfolios · before trading costs</p>
            </div>
            <span className="mini-label">SYNTHETIC SAMPLE</span>
          </div>
          <ReturnsChart
            data={data.timeline}
            series={[
              ...chartSignals.map((signal) => ({
                key: signal.signal_id,
                label: signal.name,
              })),
              { key: "benchmark", label: "Benchmark" },
            ]}
          />
          <div className="chart-footnote">
            <Clock3 size={13} /> Deterministic daily data generated for demonstration.
          </div>
        </article>

        <article className="panel info-panel">
          <div className="panel-heading">
            <div>
              <h2 className="panel-title">Research workflow</h2>
              <p className="panel-subtitle">Current working vertical slice</p>
            </div>
          </div>
          <div className="workflow-steps">
            <div className="workflow-step workflow-complete">
              <span className="workflow-number">01</span>
              <div><strong>Evaluate signals</strong><span>IC, Rank IC, ICIR and turnover</span></div>
              <span className="workflow-check">✓</span>
            </div>
            <div className="workflow-step workflow-complete">
              <span className="workflow-number">02</span>
              <div><strong>Select on training data</strong><span>Chronological 70/30 split</span></div>
              <span className="workflow-check">✓</span>
            </div>
            <div className="workflow-step">
              <span className="workflow-number">03</span>
              <div><strong>Simulate constraints</strong><span>Daily-bar delay and turnover cost</span></div>
              <span className="workflow-next">ACTIVE</span>
            </div>
          </div>
          <Link className="inline-link" href="/signals">
            Explore signal evaluation <ArrowUpRight size={14} />
          </Link>
        </article>
      </section>

      <section className="panel">
        <div className="panel-heading">
          <div>
            <h2 className="panel-title">Signal snapshot</h2>
            <p className="panel-subtitle">Metrics calculated from the sample panel</p>
          </div>
          <Link className="inline-link" href="/signals">
            View all signals <ArrowUpRight size={14} />
          </Link>
        </div>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr><th>Signal</th><th>Mean IC</th><th>Rank IC</th><th>ICIR</th><th>Hit ratio</th><th>Sample IR</th></tr>
            </thead>
            <tbody>
              {data.signals.map((signal, index) => (
                <tr key={signal.signal_id}>
                  <td className="signal-name">
                    <span className="signal-dot" style={{ background: signalColors[index % signalColors.length] }} />
                    {signal.name}
                  </td>
                  <td className={signal.mean_ic >= 0 ? "positive-value" : "negative-value"}>{formatIc(signal.mean_ic)}</td>
                  <td>{formatIc(signal.rank_ic)}</td>
                  <td>{formatIr(signal.icir)}</td>
                  <td>{formatPercent(signal.hit_ratio)}</td>
                  <td>{formatIr(signal.simulated_ir)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
