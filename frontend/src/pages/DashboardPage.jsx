import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  PiggyBank,
  Plus,
  Wallet,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import { useToast } from "../hooks/useToast";
import { TransactionModal } from "../components/TransactionModal";
import { currentYearMonth, formatCurrency, formatDate, MONTH_OPTIONS } from "../utils/format";

export function DashboardPage() {
  const { currency } = useAuth();
  const { showToast } = useToast();
  const initial = currentYearMonth();

  const [year, setYear] = useState(initial.year);
  const [month, setMonth] = useState(initial.month);
  const [data, setData] = useState(null);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [txModalOpen, setTxModalOpen] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [dash, cats] = await Promise.all([
        api.getDashboard(year, month),
        api.listCategories(),
      ]);
      setData(dash);
      setCategories(cats);
    } catch (err) {
      setError(err.message || "Could not load dashboard.");
    } finally {
      setLoading(false);
    }
  }, [year, month]);

  useEffect(() => {
    load();
  }, [load]);

  const yearChoices = [];
  for (let y = initial.year - 3; y <= initial.year + 1; y += 1) yearChoices.push(y);

  const incomeVsExpenseData = (data?.income_vs_expenses || []).map((p) => ({
    label: p.label,
    Income: Number(p.income),
    Expenses: Number(p.expense),
  }));

  const categoryData = (data?.category_distribution || []).map((c) => ({
    name: c.name,
    value: Number(c.total),
    color: c.color,
  }));

  const trendData = (data?.spending_trends || []).map((pt) => ({
    day: pt.date.slice(-2),
    Spent: Number(pt.amount),
  }));

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Dashboard</h1>
          <p className="page-subtitle">Real-time snapshot of your income, spending, and budget health.</p>
        </div>
        <div className="header-actions">
          <select
            aria-label="Select month"
            className="select"
            style={{ width: 132 }}
            value={month}
            onChange={(e) => setMonth(Number(e.target.value))}
          >
            {MONTH_OPTIONS.map((m) => (
              <option key={m.value} value={m.value}>{m.label}</option>
            ))}
          </select>
          <select
            aria-label="Select year"
            className="select"
            style={{ width: 92 }}
            value={year}
            onChange={(e) => setYear(Number(e.target.value))}
          >
            {yearChoices.map((y) => (
              <option key={y} value={y}>{y}</option>
            ))}
          </select>
          <button type="button" className="btn btn-primary" onClick={() => setTxModalOpen(true)}>
            <Plus size={15} />
            Add transaction
          </button>
        </div>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}

      {data?.budget_alerts?.length > 0 && (
        <div className="alert alert-warning">
          <AlertTriangle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            {data.budget_alerts.map((msg, i) => (
              <div key={i}>{msg}</div>
            ))}
          </div>
        </div>
      )}

      {loading && !data ? (
        <div className="loading-state">Loading financial overview...</div>
      ) : (
        <>
          <div className="kpi-grid">
            <div className="kpi-card">
              <div className="kpi-label">
                <span>Monthly income</span>
                <ArrowUpRight size={15} color="var(--success)" />
              </div>
              <div className="kpi-value income">
                {formatCurrency(data?.total_monthly_income, currency)}
              </div>
              <div className="kpi-meta">Net this month: {formatCurrency(data?.monthly_net, currency)}</div>
            </div>

            <div className="kpi-card">
              <div className="kpi-label">
                <span>Monthly expenses</span>
                <ArrowDownRight size={15} color="var(--danger)" />
              </div>
              <div className="kpi-value">
                {formatCurrency(data?.total_monthly_expenses, currency)}
              </div>
              <div className="kpi-meta">
                Top category:{" "}
                {data?.highest_spending_category ? data.highest_spending_category.name : "None yet"}
              </div>
            </div>

            <div className="kpi-card">
              <div className="kpi-label">
                <span>Available balance</span>
                <Wallet size={15} color="var(--text-muted)" />
              </div>
              <div className="kpi-value">
                {formatCurrency(data?.available_balance, currency)}
              </div>
              <div className="kpi-meta">All-time income minus expenses</div>
            </div>

            <div className="kpi-card">
              <div className="kpi-label">
                <span>Remaining budget</span>
                <PiggyBank size={15} color="var(--text-muted)" />
              </div>
              {data?.overall_budget ? (
                <>
                  <div
                    className={`kpi-value ${
                      data.budget_status === "exceeded" ? "expense" : ""
                    }`}
                  >
                    {formatCurrency(data.remaining_monthly_budget, currency)}
                  </div>
                  <div className="kpi-meta" style={{ display: "flex", alignItems: "center", gap: 6 }}>
                    <span className={`badge badge-${data.budget_status}`}>
                      {data.budget_utilization_percent.toFixed(1)}% used
                    </span>
                    <span>of {formatCurrency(data.overall_budget, currency)}</span>
                  </div>
                </>
              ) : (
                <>
                  <div className="kpi-value" style={{ color: "var(--text-muted)" }}>—</div>
                  <div className="kpi-meta">
                    <Link to="/budgets" style={{ color: "var(--accent)", fontWeight: 500 }}>
                      Set a monthly budget
                    </Link>
                  </div>
                </>
              )}
            </div>
          </div>

          <div className="charts-grid">
            <div className="card">
              <div className="card-header">
                <h2 className="card-title">Income vs. Expenses (6 months)</h2>
              </div>
              <div style={{ width: "100%", height: 260 }}>
                <ResponsiveContainer>
                  <BarChart data={incomeVsExpenseData} margin={{ top: 6, right: 8, left: 0, bottom: 0 }}>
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
                <h2 className="card-title">Expense Distribution</h2>
              </div>
              {categoryData.length === 0 ? (
                <div className="empty-state" style={{ padding: "56px 12px" }}>
                  <p style={{ margin: 0 }}>No expenses recorded for this month.</p>
                </div>
              ) : (
                <div style={{ width: "100%", height: 260 }}>
                  <ResponsiveContainer>
                    <PieChart>
                      <Pie
                        data={categoryData}
                        dataKey="value"
                        nameKey="name"
                        innerRadius={56}
                        outerRadius={90}
                        paddingAngle={2}
                      >
                        {categoryData.map((entry, idx) => (
                          <Cell key={idx} fill={entry.color} />
                        ))}
                      </Pie>
                      <Tooltip formatter={(val) => formatCurrency(val, currency)} />
                      <Legend wrapperStyle={{ fontSize: 12 }} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>

          <div className="grid-2">
            <div className="card">
              <div className="card-header">
                <h2 className="card-title">Daily Spending Trend</h2>
              </div>
              <div style={{ width: "100%", height: 230 }}>
                <ResponsiveContainer>
                  <AreaChart data={trendData} margin={{ top: 6, right: 8, left: 0, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
                    <XAxis dataKey="day" tick={{ fontSize: 11, fill: "#64748b" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#64748b" }} width={54} />
                    <Tooltip formatter={(val) => formatCurrency(val, currency)} />
                    <Area
                      type="monotone"
                      dataKey="Spent"
                      stroke="#0f766e"
                      fill="#ccfbf1"
                      strokeWidth={2}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="card">
              <div className="card-header">
                <h2 className="card-title">Recent Transactions</h2>
                <Link to="/transactions" style={{ fontSize: 12.5, color: "var(--accent)", fontWeight: 500 }}>
                  View all
                </Link>
              </div>
              {data?.recent_transactions?.length === 0 ? (
                <div className="empty-state" style={{ padding: "36px 12px" }}>
                  <p style={{ margin: 0 }}>No transactions yet. Add your first one to get started.</p>
                </div>
              ) : (
                <div className="table-wrap">
                  <table className="table">
                    <thead>
                      <tr>
                        <th>Transaction</th>
                        <th>Date</th>
                        <th className="text-right">Amount</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(data?.recent_transactions || []).map((tx) => (
                        <tr key={tx.id}>
                          <td>
                            <div style={{ fontWeight: 500 }}>{tx.title}</div>
                            <span className="cat-pill">
                              <span className="cat-dot" style={{ background: tx.category_color }} />
                              {tx.category_name}
                            </span>
                          </td>
                          <td style={{ color: "var(--text-muted)", fontSize: 12.5 }}>
                            {formatDate(tx.transaction_date)}
                          </td>
                          <td className={`text-right ${tx.type === "income" ? "amount-income" : "amount-expense"}`}>
                            {tx.type === "income" ? "+" : "-"}
                            {formatCurrency(tx.amount, currency)}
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

      <TransactionModal
        open={txModalOpen}
        onClose={() => setTxModalOpen(false)}
        categories={categories}
        onSaved={() => {
          showToast("Transaction saved.", "success");
          load();
        }}
      />
    </div>
  );
}
