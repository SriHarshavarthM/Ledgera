import { useEffect, useState } from "react";
import { Modal } from "./Modal";
import { api } from "../services/api";

export function BudgetModal({
  open,
  onClose,
  onSaved,
  year,
  month,
  expenseCategories,
  defaultThreshold = 80,
  editing = null,
}) {
  const [categoryId, setCategoryId] = useState("");
  const [amount, setAmount] = useState("");
  const [threshold, setThreshold] = useState(String(defaultThreshold));
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!open) return;
    setError("");
    if (editing) {
      setCategoryId(editing.category_id ? String(editing.category_id) : "");
      setAmount(editing.amount);
      setThreshold(String(editing.warning_threshold));
    } else {
      setCategoryId("");
      setAmount("");
      setThreshold(String(defaultThreshold));
    }
  }, [open, editing, defaultThreshold]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    const num = Number(amount);
    const thr = Number(threshold);
    if (!Number.isFinite(num) || num <= 0) return setError("Budget amount must be positive.");
    if (!Number.isInteger(thr) || thr < 1 || thr > 100) {
      return setError("Warning threshold must be between 1 and 100.");
    }

    setSaving(true);
    try {
      if (editing) {
        await api.updateBudget(editing.id, {
          amount: num.toFixed(2),
          warning_threshold: thr,
        });
      } else {
        await api.createBudget({
          category_id: categoryId ? Number(categoryId) : null,
          year,
          month,
          amount: num.toFixed(2),
          warning_threshold: thr,
        });
      }
      onSaved?.(Boolean(editing));
      onClose?.();
    } catch (err) {
      setError(err.message || "Could not save budget.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={editing ? `Edit ${editing.category_name}` : "Create Monthly Budget"}
      footer={
        <>
          <button type="button" className="btn btn-secondary" onClick={onClose} disabled={saving}>
            Cancel
          </button>
          <button type="submit" form="budget-form" className="btn btn-primary" disabled={saving}>
            {saving ? "Saving..." : editing ? "Save budget" : "Create budget"}
          </button>
        </>
      }
    >
      <form id="budget-form" onSubmit={handleSubmit}>
        {error && <div className="alert alert-danger">{error}</div>}

        {!editing && (
          <div className="form-group">
            <label className="form-label" htmlFor="b-cat">Scope</label>
            <select
              id="b-cat"
              className="select"
              value={categoryId}
              onChange={(e) => setCategoryId(e.target.value)}
            >
              <option value="">Overall Monthly Budget</option>
              {expenseCategories.map((c) => (
                <option key={c.id} value={c.id}>
                  Category: {c.name}
                </option>
              ))}
            </select>
          </div>
        )}

        <div className="form-row">
          <div className="form-group">
            <label className="form-label" htmlFor="b-amount">Budget limit</label>
            <input
              id="b-amount"
              type="number"
              step="0.01"
              min="0.01"
              required
              className="input"
              placeholder="0.00"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
            />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="b-threshold">Warning threshold (%)</label>
            <input
              id="b-threshold"
              type="number"
              min="1"
              max="100"
              required
              className="input"
              value={threshold}
              onChange={(e) => setThreshold(e.target.value)}
            />
          </div>
        </div>
        <p className="form-hint" style={{ margin: 0 }}>
          You will receive a warning when spending reaches {threshold || 80}% of this budget.
        </p>
      </form>
    </Modal>
  );
}
