"use client";

import { Download, Search } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { ErrorState, LoadingState } from "@/components/load-state";
import { apiRequest, apiUrl, type Overview, type SignalMetric } from "@/lib/api";
import { formatIc, formatIr, formatPercent } from "@/lib/format";

export default function SignalsPage() {
  const [data, setData] = useState<Overview | null>(null);
  const [query, setQuery] = useState("");
  const [sortKey, setSortKey] = useState<keyof SignalMetric>("mean_ic");
  const [error, setError] = useState("");

  const loadSignals = useCallback(async () => {
    try {
      const response = await apiRequest<Overview>("/signals");
      setError("");
      setData(response);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : "Unexpected API error.");
    }
  }, []);

  useEffect(() => {
    let active = true;
    apiRequest<Overview>("/signals")
      .then((response) => {
        if (active) {
          setData(response);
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

  const filteredSignals = useMemo(() => {
    if (!data) return [];
    return data.signals
      .filter((signal) => signal.name.toLowerCase().includes(query.toLowerCase()))
      .sort((left, right) => {
        const leftValue = left[sortKey];
        const rightValue = right[sortKey];
        if (typeof leftValue !== "number" || typeof rightValue !== "number") return 0;
        return rightValue - leftValue;
      });
  }, [data, query, sortKey]);

  if (error) {
    return <ErrorState message={error} onRetry={() => { setError(""); void loadSignals(); }} />;
  }
  if (!data) return <LoadingState label="Calculating sample signal metrics…" />;

  return (
    <>
      <div className="page-heading">
        <div>
          <p className="eyebrow">SIGNAL QUALITY</p>
          <h1 className="page-title">Evaluate predictive signals.</h1>
          <p className="page-subtitle">
            Cross-sectional quality metrics calculated on every date in the active dataset.
          </p>
        </div>
        <a className="button-secondary" href={apiUrl(`/datasets/${data.dataset.id}/csv`)} download>
          <Download size={15} /> Download panel
        </a>
      </div>

      <div className="dataset-notice">
        <Search size={14} />
        <span>
          <strong>Definitions:</strong> IC is cross-sectional Pearson correlation; Rank IC uses
          ranked values. ICIR is mean period IC divided by its period standard deviation (not
          annualized).
        </span>
      </div>

      <section className="panel">
        <div className="toolbar-row">
          <div>
            <h2 className="panel-title">Signal evaluation table</h2>
            <p className="panel-subtitle">
              {data.periods} cross-sections · {data.assets.length} assets · {data.dataset.name}
            </p>
          </div>
          <div className="toolbar-controls">
            <label className="search-control">
              <Search size={15} />
              <input
                aria-label="Filter signals"
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Filter signals…"
                value={query}
              />
            </label>
            <select
              aria-label="Sort signals"
              className="filter-select"
              onChange={(event) => setSortKey(event.target.value as keyof SignalMetric)}
              value={sortKey}
            >
              <option value="mean_ic">Sort: Mean IC</option>
              <option value="rank_ic">Sort: Rank IC</option>
              <option value="icir">Sort: ICIR</option>
              <option value="simulated_ir">Sort: Sample IR</option>
              <option value="hit_ratio">Sort: Hit ratio</option>
            </select>
          </div>
        </div>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Signal</th><th>Mean IC</th><th>Rank IC</th><th>ICIR</th>
                <th>Hit ratio</th><th>Mean turnover</th><th>Sample IR</th><th>Cross-sections</th>
              </tr>
            </thead>
            <tbody>
              {filteredSignals.map((signal) => (
                <tr key={signal.signal_id}>
                  <td className="signal-name">{signal.name}</td>
                  <td className={signal.mean_ic >= 0 ? "positive-value" : "negative-value"}>{formatIc(signal.mean_ic)}</td>
                  <td>{formatIc(signal.rank_ic)}</td>
                  <td>{formatIr(signal.icir)}</td>
                  <td>{formatPercent(signal.hit_ratio)}</td>
                  <td>{formatPercent(signal.mean_turnover)}</td>
                  <td>{formatIr(signal.simulated_ir)}</td>
                  <td>{signal.observations}</td>
                </tr>
              ))}
              {filteredSignals.length === 0 && (
                <tr><td colSpan={8} className="empty-row">No signals match “{query}”.</td></tr>
              )}
            </tbody>
          </table>
        </div>
        <div className="table-footer">
          <span>Showing {filteredSignals.length} of {data.signals.length} signals</span>
          <span>Hit ratio compares forecast direction with forward-return direction</span>
        </div>
      </section>

      <section className="signal-method-grid">
        <article className="panel method-card">
          <span className="method-index">01</span>
          <h3>Cross-sectional IC</h3>
          <p>For each date, correlate forecast values across assets with matching forward returns, then average the daily correlations.</p>
        </article>
        <article className="panel method-card">
          <span className="method-index">02</span>
          <h3>ICIR</h3>
          <p>Mean daily IC divided by the standard deviation of daily IC. It describes consistency; it is not the portfolio Information Ratio.</p>
        </article>
        <article className="panel method-card">
          <span className="method-index">03</span>
          <h3>Turnover</h3>
          <p>One-way portfolio turnover is half the sum of absolute changes in normalized market-neutral asset weights.</p>
        </article>
      </section>
    </>
  );
}
