import { useEffect, useMemo, useState } from "react";
import { Modal } from "./Modal";
import { api } from "../services/api";
import { generateIdempotencyKey, todayISO } from "../utils/format";

export function TransactionModal({
  open,
  onClose,
  onSaved,
  categories,
  initialType = "expense",
  editing = null,
}) {
  const [type, setType] = useState(initialType);
  const [title, setTitle] = useState("");
  const [amount, setAmount] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [transactionDate, setTransactionDate] = useState(todayISO());
  const [description, setDescription] = useState("");
  const [isRecurring, setIsRecurring] = useState(false);
  const [recurrenceInterval, setRecurrenceInterval] = useState("monthly");
  const [idempotencyKey, setIdempotencyKey] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  const filteredCategories = useMemo(
    () => categories.filter((c) => c.type === type),
    [categories, type]
  );

  useEffect(() => {
    if (!open) return;
    setError("");
    if (editing) {
      setType(editing.type);
      setTitle(editing.title);
      setAmount(editing.amount);
      setCategoryId(String(editing.category_id));
      setTransactionDate(editing.transaction_date);
      setDescription(editing.description || "");
      setIsRecurring(Boolean(editing.is_recurring));
      setRecurrenceInterval(editing.recurrence_interval || "monthly");
      setIdempotencyKey("");
    } else {
      setType(initialType);
      setTitle("");
      setAmount("");
      const firstCat = categories.find((c) => c.type === initialType);
      setCategoryId(firstCat ? String(firstCat.id) : "");
      setTransactionDate(todayISO());
      setDescription("");
      setIsRecurring(false);
      setRecurrenceInterval("monthly");
      setIdempotencyKey(generateIdempotencyKey());
    }
  }, [open, editing, initialType, categories]);

  // Keep categoryId aligned when user switches income/expense type
  useEffect(() => {
    if (!open) return;
    const valid = filteredCategories.some((c) => String(c.id) === String(categoryId));
    if (!valid) {
      setCategoryId(filteredCategories[0] ? String(filteredCategories[0].id) : "");
    }
  }, [type, filteredCategories, categoryId, open]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    const num = Number(amount);
    if (!title.trim()) return setError("Please enter a title.");
    if (!Number.isFinite(num) || num <= 0) return setError("Amount must be greater than zero.");
    if (!categoryId) return setError("Please select a category.");

    const payload = {
      title: title.trim(),
      amount: num.toFixed(2),
      type,
      category_id: Number(categoryId),
      transaction_date: transactionDate,
      description: description.trim(),
      is_recurring: isRecurring,
      recurrence_interval: isRecurring ? recurrenceInterval : null,
    };

    setSaving(true);
    try {
      let saved;
      if (editing) {
        saved = await api.updateTransaction(editing.id, payload);
      } else {
        saved = await api.createTransaction({
          ...payload,
          idempotency_key: idempotencyKey || generateIdempotencyKey(),
        });
      }
      onSaved?.(saved, Boolean(editing));
      onClose?.();
    } catch (err) {
      setError(err.message || "Could not save transaction.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={editing ? "Edit Transaction" : `Add ${type === "income" ? "Income" : "Expense"}`}
      footer={
        <>
          <button type="button" className="btn btn-secondary" onClick={onClose} disabled={saving}>
            Cancel
          </button>
          <button
            type="submit"
            form="tx-form"
            className="btn btn-primary"
            disabled={saving}
          >
            {saving ? "Saving..." : editing ? "Save changes" : "Add transaction"}
          </button>
        </>
      }
    >
      <form id="tx-form" onSubmit={handleSubmit}>
        {error && <div className="alert alert-danger">{error}</div>}

        <div className="form-row">
          <div className="form-group">
            <label className="form-label" htmlFor="tx-type">Type</label>
            <select
              id="tx-type"
              className="select"
              value={type}
              onChange={(e) => setType(e.target.value)}
            >
              <option value="expense">Expense</option>
              <option value="income">Income</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="tx-amount">Amount</label>
            <input
              id="tx-amount"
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
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="tx-title">Title</label>
          <input
            id="tx-title"
            type="text"
            required
            maxLength={120}
            className="input"
            placeholder={type === "income" ? "e.g., Monthly Salary" : "e.g., Grocery Store"}
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />
        </div>

        <div className="form-row">
          <div className="form-group">
            <label className="form-label" htmlFor="tx-category">Category</label>
            <select
              id="tx-category"
              className="select"
              required
              value={categoryId}
              onChange={(e) => setCategoryId(e.target.value)}
            >
              {filteredCategories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="tx-date">Date</label>
            <input
              id="tx-date"
              type="date"
              required
              className="input"
              value={transactionDate}
              onChange={(e) => setTransactionDate(e.target.value)}
            />
          </div>
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="tx-desc">Description (optional)</label>
          <textarea
            id="tx-desc"
            maxLength={500}
            className="textarea"
            placeholder="Add notes or context..."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </div>

        <label className="checkbox-row">
          <input
            type="checkbox"
            checked={isRecurring}
            onChange={(e) => setIsRecurring(e.target.checked)}
          />
          <span>Recurring {type}</span>
        </label>

        {isRecurring && (
          <div className="form-group">
            <label className="form-label" htmlFor="tx-interval">Recurrence interval</label>
            <select
              id="tx-interval"
              className="select"
              value={recurrenceInterval}
              onChange={(e) => setRecurrenceInterval(e.target.value)}
            >
              <option value="weekly">Weekly</option>
              <option value="biweekly">Bi-weekly</option>
              <option value="monthly">Monthly</option>
              <option value="yearly">Yearly</option>
            </select>
          </div>
        )}
      </form>
    </Modal>
  );
}
