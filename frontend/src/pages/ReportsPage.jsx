import { useCallback, useEffect, useState } from "react";
import { Download } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import { formatCurrency } from "../utils/format";

function firstDayOfMonth() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-01`;
}

function lastDayOfMonth() {
  const now = new Date();
  const last = new Date(now.getFullYear(), now.getMonth() + 1, 0);
  return `${last.getFullYear()}-${String(last.getMonth() + 1).padStart(2, "0")}-${String(last.getDate()).padStart(2, "0")}`;
}

export function ReportsPage() {
  const { currency } = useAuth();
  const [startDate, setStartDate] = useState(firstDayOfMonth());
  const [endDate, setEndDate] = useState(lastDayOfMonth());
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await api.getReportSummary(startDate, endDate);
      setReport(data);
    } catch (err) {
      setError(err.message || "Could not load report.");
    } finally {
      setLoading(false);
    }
  }, [startDate, endDate]);

  useEffect(() => {
    load();
  }, [load]);

  const setPresetYear = () => {
    const y = new Date().getFullYear();
    setStartDate(`${y}-01-01`);
    setEndDate(`${y}-12-31`);
  };

  const setPresetMonth = () => {
    setStartDate(firstDayOfMonth());
    setEndDate(lastDayOfMonth());
  };

  const chartData = (report?.income_vs_expenses || []).map((p) => ({
    label: p.label,
    Income: Number(p.income),
    Expenses: Number(p.expense),
  }));

  const csvUrl = api.exportCsvUrl({ start_date: startDate, end_date: endDate });

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Reports &amp; Analytics</h1>
          <p className="page-subtitle">Analyze spending breakdowns, savings rate, and export CSV reports.</p>
        </div>
        <div className="header-actions">
          <button type="button" className="btn btn-secondary btn-sm" onClick={setPresetMonth}>
            This month
          </button>
          <button type="button" className="btn btn-secondary btn-sm" onClick={setPresetYear}>
            This year
          </button>
          <a href={csvUrl} className="btn btn-primary btn-sm" download>
            <Download size={14} />
            Export CSV
          </a>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 16 }}>
        <div className="filters-bar" style={{ marginBottom: 0 }}>
          <div className="field" style={{ maxWidth: 200 }}>
            <label className="form-label" htmlFor="rep-start">Start date</label>
            <input
              id="rep-start"
              type="date"
              className="input"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
            />
          </div>
          <div className="field" style={{ maxWidth: 200 }}>
            <label className="form-label" htmlFor="rep-end">End date</label>
            <input
              id="rep-end"
              type="date"
              className="input"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
            />
          </div>
        </div>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}

      {loading ? (
        <div className="loading-state">Generating financial report...</div>
      ) : (
        <>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">Total income</div>
              <div className="kpi-value income">{formatCurrency(report?.total_income, currency)}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Total expenses</div>
              <div className="kpi-value">{formatCurrency(report?.total_expenses, currency)}</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Net savings</div>
              <div className={`kpi-value ${Number(report?.net_savings) < 0 ? "expense" : ""}`}>
                {formatCurrency(report?.net_savings, currency)}
              </div>
              <div className="kpi-meta">Savings rate: {report?.savings_rate_percent?.toFixed(1)}%</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-label">Highest / Lowest spend</div>
              <div style={{ fontSize: 13.5, fontWeight: 600 }}>
                {report?.highest_spending_category ? report.highest_spending_category.name : "—"}
              </div>
              <div className="kpi-meta">
                Lowest:{" "}
                {report?.lowest_spending_category ? report.lowest_spending_category.name : "—"}
              </div>
            </div>
          </div>

          <div className="charts-grid">
            <div className="card">
              <div className="card-header">
                <h2 className="card-title">Income vs. Expenses Comparison</h2>
              </div>
              <div style={{ width: "100%", height: 280 }}>
                <ResponsiveContainer>
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="label" tick={{ fontSize: 12, fill: "#64748b" }} />
                    <YAxis tick={{ fontSize: 12, fill: "#64748b" }} width={58} />
                    <Tooltip formatter={(val) => formatCurrency(val, currency)} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="Income" fill="#059669" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Expenses" fill="#0f172a" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <h2 className="card-title">Category Breakdown</h2>
              </div>
              {report?.category_breakdown?.length === 0 ? (
                <div className="empty-state">
                  <p style={{ margin: 0 }}>No expense data in this date range.</p>
                </div>
              ) : (
                <div className="table-wrap">
                  <table className="table">
                    <thead>
                      <tr>
                        <th>Category</th>
                        <th className="text-right">Share</th>
                        <th className="text-right">Total</th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.category_breakdown.map((c) => (
                        <tr key={c.category_id}>
                          <td>
                            <span className="cat-pill">
                              <span className="cat-dot" style={{ background: c.color }} />
                              {c.name}
                            </span>
                          </td>
                          <td className="text-right tabular" style={{ color: "var(--text-muted)" }}>
                            {c.percentage.toFixed(1)}%
                          </td>
                          <td className="text-right tabular" style={{ fontWeight: 600 }}>
                            {formatCurrency(c.total, currency)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
