export type Point = { week: string; category: string; net_assets: number; var_week: number; n_funds: number };
export type Overview = {
  summary: { last_week: string; first_week: string; weeks: number; rows: number };
  totals: { week: string; total: number; n_funds: number }[];
  series: Point[];
};
export type Score = { rmse: number; mae: number; r2: number; directional_acc: number };
export type Metrics = {
  regression: {
    cutoff: string; n_train: number; n_test: number; main_model: string;
    models: Record<string, Score>;
    rmse_by_category: Record<string, number>;
    importances: [string, number][];
  };
  clustering: { categories: string[]; regimes: ({ regime: number; weeks: number } & Record<string, number>)[] };
};
export type Forecast = {
  history: { week: string; category: string; actual: number; predicted: number; split: "train" | "test" }[];
  next_week: { category: string; from_week: string; predicted: number }[];
};
export type Regime = { week: string; regime: number };
export type StreamStatus = {
  state: "idle" | "running" | "done"; ingested: number; expected: number; points: { week: string; total: number }[];
  forecast: { from_week: string; predictions: { category: string; predicted: number }[] } | null;
  evaluations: { week: string; hits: number; n: number; mae: number }[];
};
export type UpdateStatus = {
  state: "idle" | "running" | "error"; last_check: string | null; new_weeks: string[];
  data_through: string | null; version: number; message: string;
};
