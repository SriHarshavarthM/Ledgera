import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Pencil, Plus, Trash2 } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import { useToast } from "../hooks/useToast";
import { BudgetModal } from "../components/BudgetModal";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { currentYearMonth, formatCurrency, MONTH_OPTIONS } from "../utils/format";

function BudgetCard({ budget, currency, onEdit, onDelete }) {
  const clamped = Math.min(100, Math.max(0, budget.utilization_percent));
  const statusLabel =
    budget.status === "exceeded"
      ? "Budget exceeded"
      : budget.status === "warning"
      ? "Approaching limit"
      : "On track";

  return (
    <div className="card">
      <div className="card-header" style={{ marginBottom: 10 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span className="cat-dot" style={{ background: budget.category_color }} />
          <h3 className="card-title">{budget.category_name}</h3>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 4 }}>
          <span className={`badge badge-${budget.status}`}>{statusLabel}</span>
          <button type="button" className="btn-ghost" onClick={() => onEdit(budget)} aria-label="Edit budget">
            <Pencil size={14} />
          </button>
          <button type="button" className="btn-ghost" onClick={() => onDelete(budget)} aria-label="Delete budget">
            <Trash2 size={14} color="var(--danger)" />
          </button>
        </div>
      </div>

      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 13, marginBottom: 8 }}>
        <span className="tabular">
          <strong>{formatCurrency(budget.spent, currency)}</strong> spent of{" "}
          {formatCurrency(budget.amount, currency)}
        </span>
        <span className="tabular" style={{ fontWeight: 600 }}>
          {budget.utilization_percent.toFixed(1)}%
        </span>
      </div>

      <div className="progress-track">
        <div className={`progress-fill ${budget.status}`} style={{ width: `${clamped}%` }} />
      </div>

      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          marginTop: 8,
          fontSize: 12,
          color: "var(--text-muted)",
        }}
      >
        <span>
          Remaining:{" "}
          <strong style={{ color: Number(budget.remaining) < 0 ? "var(--danger)" : "var(--text)" }}>
            {formatCurrency(budget.remaining, currency)}
          </strong>
        </span>
        <span>Warning at {budget.warning_threshold}%</span>
      </div>
    </div>
  );
}

export function BudgetsPage() {
  const { user, currency } = useAuth();
  const { showToast } = useToast();
  const initial = currentYearMonth();

  const [year, setYear] = useState(initial.year);
  const [month, setMonth] = useState(initial.month);
  const [summary, setSummary] = useState(null);
  const [expenseCats, setExpenseCats] = useState([]);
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
      const [sum, cats] = await Promise.all([
        api.getBudgets(year, month),
        api.listCategories("expense"),
      ]);
      setSummary(sum);
      setExpenseCats(cats);
    } catch (err) {
      setError(err.message || "Could not load budgets.");
    } finally {
      setLoading(false);
    }
  }, [year, month]);

  useEffect(() => {
    load();
  }, [load]);

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.deleteBudget(deleteTarget.id);
      showToast("Budget deleted.", "success");
      setDeleteTarget(null);
      load();
    } catch (err) {
      showToast(err.message || "Failed to delete budget.", "error");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Budget Management</h1>
          <p className="page-subtitle">Set overall and category-wise monthly spending limits with custom alerts.</p>
        </div>
        <div className="header-actions">
          <select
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
            New budget
          </button>
        </div>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}

      {summary?.alerts?.length > 0 && (
        <div className="alert alert-warning">
          <AlertTriangle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
          <div>
            {summary.alerts.map((msg, i) => (
              <div key={i}>{msg}</div>
            ))}
          </div>
        </div>
      )}

      {loading ? (
        <div className="loading-state">Loading budgets...</div>
      ) : !summary?.overall_budget && summary?.category_budgets?.length === 0 ? (
        <div className="card">
          <div className="empty-state">
            <h3>No budgets set for this month</h3>
            <p>Create an overall monthly budget or category-specific spending caps.</p>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => {
                setEditing(null);
                setModalOpen(true);
              }}
            >
              Create first budget
            </button>
          </div>
        </div>
      ) : (
        <>
          {summary?.overall_budget && (
            <div style={{ marginBottom: 16 }}>
              <BudgetCard
                budget={summary.overall_budget}
                currency={currency}
                onEdit={(b) => {
                  setEditing(b);
                  setModalOpen(true);
                }}
                onDelete={setDeleteTarget}
              />
            </div>
          )}

          {summary?.category_budgets?.length > 0 && (
            <>
              <h2 style={{ fontSize: 15, margin: "8px 0 12px" }}>Category Budgets</h2>
              <div className="grid-2">
                {summary.category_budgets.map((b) => (
                  <BudgetCard
                    key={b.id}
                    budget={b}
                    currency={currency}
                    onEdit={(item) => {
                      setEditing(item);
                      setModalOpen(true);
                    }}
                    onDelete={setDeleteTarget}
                  />
                ))}
              </div>
            </>
          )}
        </>
      )}

      <BudgetModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        year={year}
        month={month}
        expenseCategories={expenseCats}
        defaultThreshold={user?.preference?.budget_warning_threshold || 80}
        editing={editing}
        onSaved={(isEdit) => {
          showToast(isEdit ? "Budget updated." : "Budget created.", "success");
          load();
        }}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete budget"
        message={`Remove the budget for "${deleteTarget?.category_name}"?`}
        loading={deleting}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
