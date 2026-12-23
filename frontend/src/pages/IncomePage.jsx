import { useCallback, useEffect, useState } from "react";
import { Pencil, Plus, Repeat, Trash2, TrendingUp } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import { useToast } from "../hooks/useToast";
import { TransactionModal } from "../components/TransactionModal";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { currentYearMonth, formatCurrency, formatDate, MONTH_OPTIONS } from "../utils/format";

export function IncomePage() {
  const { currency } = useAuth();
  const { showToast } = useToast();
  const initial = currentYearMonth();

  const [year, setYear] = useState(initial.year);
  const [month, setMonth] = useState(initial.month);
  const [summary, setSummary] = useState(null);
  const [records, setRecords] = useState([]);
  const [categories, setCategories] = useState([]);
  const [recurringOnly, setRecurringOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [sum, txRes, cats] = await Promise.all([
        api.getIncomeSummary(year, month),
        api.listTransactions({
          type: "income",
          recurring_only: recurringOnly,
          page_size: 50,
          sort_by: "date",
          sort_order: "desc",
        }),
        api.listCategories(),
      ]);
      setSummary(sum);
      setRecords(txRes.items);
      setCategories(cats);
    } catch (err) {
      setError(err.message || "Could not load income records.");
    } finally {
      setLoading(false);
    }
  }, [year, month, recurringOnly]);

  useEffect(() => {
    load();
  }, [load]);

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.deleteTransaction(deleteTarget.id);
      showToast("Income record deleted.", "success");
      setDeleteTarget(null);
      load();
    } catch (err) {
      showToast(err.message || "Could not delete record.", "error");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Income Management</h1>
          <p className="page-subtitle">Track salaries, freelance work, and recurring income sources.</p>
        </div>
        <div className="header-actions">
          <select
            className="select"
            style={{ width: 130 }}
            value={month}
            onChange={(e) => setMonth(Number(e.target.value))}
          >
            {MONTH_OPTIONS.map((m) => (
              <option key={m.value} value={m.value}>{m.label}</option>
            ))}
          </select>
          <select
            className="select"
            style={{ width: 92 }}
            value={year}
            onChange={(e) => setYear(Number(e.target.value))}
          >
            {[initial.year - 2, initial.year - 1, initial.year, initial.year + 1].map((y) => (
              <option key={y} value={y}>{y}</option>
            ))}
          </select>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => {
              setEditing(null);
              setModalOpen(true);
            }}
          >
            <Plus size={15} />
            Add income
          </button>
        </div>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">
            <span>Monthly income</span>
            <TrendingUp size={15} color="var(--success)" />
          </div>
          <div className="kpi-value income">
            {formatCurrency(summary?.monthly_income, currency)}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">
            <span>Yearly income ({year})</span>
            <TrendingUp size={15} color="var(--accent)" />
          </div>
          <div className="kpi-value">
            {formatCurrency(summary?.yearly_income, currency)}
          </div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">
            <span>Recurring sources</span>
            <Repeat size={15} color="var(--text-muted)" />
          </div>
          <div className="kpi-value">{summary?.recurring_income_count ?? 0}</div>
        </div>
      </div>

      <div className="card">
        <div className="card-header">
          <h2 className="card-title">Income History</h2>
          <label className="checkbox-row" style={{ margin: 0 }}>
            <input
              type="checkbox"
              checked={recurringOnly}
              onChange={(e) => setRecurringOnly(e.target.checked)}
            />
            <span>Recurring only</span>
          </label>
        </div>

        {loading ? (
          <div className="loading-state">Loading income records...</div>
        ) : records.length === 0 ? (
          <div className="empty-state">
            <h3>No income records yet</h3>
            <p>Add your salary or other income sources to track cash flow.</p>
          </div>
        ) : (
          <div className="table-wrap">
            <table className="table">
              <thead>
                <tr>
                  <th>Source</th>
                  <th>Category</th>
                  <th>Date</th>
                  <th>Schedule</th>
                  <th className="text-right">Amount</th>
                  <th className="text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {records.map((tx) => (
                  <tr key={tx.id}>
                    <td style={{ fontWeight: 500 }}>{tx.title}</td>
                    <td>
                      <span className="cat-pill">
                        <span className="cat-dot" style={{ background: tx.category_color }} />
                        {tx.category_name}
                      </span>
                    </td>
                    <td style={{ color: "var(--text-muted)" }}>{formatDate(tx.transaction_date)}</td>
                    <td>
                      {tx.is_recurring ? (
                        <span className="badge badge-normal">{tx.recurrence_interval}</span>
                      ) : (
                        <span className="badge badge-neutral">One-time</span>
                      )}
                    </td>
                    <td className="text-right amount-income">
                      +{formatCurrency(tx.amount, currency)}
                    </td>
                    <td className="text-right">
                      <button
                        type="button"
                        className="btn-ghost"
                        onClick={() => {
                          setEditing(tx);
                          setModalOpen(true);
                        }}
                      >
                        <Pencil size={15} />
                      </button>
                      <button
                        type="button"
                        className="btn-ghost"
                        onClick={() => setDeleteTarget(tx)}
                      >
                        <Trash2 size={15} color="var(--danger)" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <TransactionModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        categories={categories}
        initialType="income"
        editing={editing}
        onSaved={(_, isEdit) => {
          showToast(isEdit ? "Income updated." : "Income added.", "success");
          load();
        }}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete income record"
        message={`Delete "${deleteTarget?.title}"?`}
        loading={deleting}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
