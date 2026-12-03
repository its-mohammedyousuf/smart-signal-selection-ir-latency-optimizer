const API_ORIGIN =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000";
const API_PREFIX = "/api/v1";

export function apiUrl(path: string): string {
  return `${API_ORIGIN}${API_PREFIX}${path}`;
}

export async function apiRequest<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(apiUrl(path), {
    ...init,
    headers: {
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
    cache: "no-store",
  });

  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as
      | { detail?: string }
      | null;
    throw new Error(body?.detail ?? `Request failed (${response.status}).`);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export interface SignalMetric {
  signal_id: string;
  name: string;
  mean_ic: number;
  rank_ic: number;
  icir: number | null;
  hit_ratio: number;
  mean_turnover: number;
  simulated_ir: number | null;
  observations: number;
}

export interface TimelinePoint {
  timestamp: string;
  benchmark: number;
  [series: string]: string | number;
}

export interface Overview {
  sample_notice: string;
  periods: number;
  assets: string[];
  signals: SignalMetric[];
  return_correlations: Record<string, Record<string, number | null>>;
  timeline: TimelinePoint[];
}

export interface PerformanceMetrics {
  net_return: number;
  annualized_volatility: number;
  annualized_sharpe: number | null;
  annualized_ir: number | null;
  max_drawdown: number;
  mean_turnover: number;
  periods: number;
}

export interface ExperimentResult {
  sample_notice: string;
  strategy: string;
  selected_signals: Array<{
    signal_id: string;
    name: string;
    training_mean_ic: number;
  }>;
  training_periods: number;
  test_periods: number;
  latency_bars: number;
  transaction_cost_bps: number;
  unconstrained: PerformanceMetrics;
  constrained: PerformanceMetrics;
  ir_retention_pct: number | null;
  timeline: Array<{
    timestamp: string;
    equity: number;
    portfolio_return: number;
    benchmark_return: number;
  }>;
  assumptions: string[];
}

export interface Experiment {
  id: string;
  created_at: string;
  configuration: {
    strategy: string;
    top_n: number;
    latency_bars: number;
    transaction_cost_bps: number;
  };
  result: ExperimentResult;
}
