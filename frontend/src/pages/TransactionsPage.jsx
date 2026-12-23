import { useCallback, useEffect, useState } from "react";
import { ArrowUpDown, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import { useToast } from "../hooks/useToast";
import { TransactionModal } from "../components/TransactionModal";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { formatCurrency, formatDate } from "../utils/format";

export function TransactionsPage() {
  const { currency } = useAuth();
  const { showToast } = useToast();

  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  // Filters
  const [search, setSearch] = useState("");
  const [type, setType] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [minAmount, setMinAmount] = useState("");
  const [maxAmount, setMaxAmount] = useState("");
  const [sortBy, setSortBy] = useState("date");
  const [sortOrder, setSortOrder] = useState("desc");
  const [page, setPage] = useState(1);

  // Modals
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [res, cats] = await Promise.all([
        api.listTransactions({
          search: search.trim(),
          type,
          category_id: categoryId,
          start_date: startDate,
          end_date: endDate,
          min_amount: minAmount,
          max_amount: maxAmount,
          sort_by: sortBy,
          sort_order: sortOrder,
          page,
          page_size: 15,
        }),
        api.listCategories(),
      ]);
      setItems(res.items);
      setTotal(res.total);
      setTotalPages(res.total_pages);
      setCategories(cats);
    } catch (err) {
      setError(err.message || "Could not load transactions.");
    } finally {
      setLoading(false);
    }
  }, [search, type, categoryId, startDate, endDate, minAmount, maxAmount, sortBy, sortOrder, page]);

  useEffect(() => {
    load();
  }, [load]);

  const toggleSort = (col) => {
    setPage(1);
    if (sortBy === col) {
      setSortOrder((o) => (o === "desc" ? "asc" : "desc"));
    } else {
      setSortBy(col);
      setSortOrder("desc");
    }
  };

  const handleResetFilters = () => {
    setSearch("");
    setType("");
    setCategoryId("");
    setStartDate("");
    setEndDate("");
    setMinAmount("");
    setMaxAmount("");
    setSortBy("date");
    setSortOrder("desc");
    setPage(1);
  };

  const handleDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await api.deleteTransaction(deleteTarget.id);
      showToast("Transaction deleted.", "success");
      setDeleteTarget(null);
      load();
    } catch (err) {
      showToast(err.message || "Failed to delete transaction.", "error");
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Transactions</h1>
          <p className="page-subtitle">Search, filter, edit, and manage all income and expenses.</p>
        </div>
        <button
          type="button"
          className="btn btn-primary"
          onClick={() => {
            setEditing(null);
            setModalOpen(true);
          }}
        >
          <Plus size={15} />
          Add transaction
        </button>
      </div>

      {error && <div className="alert alert-danger">{error}</div>}

      <div className="card" style={{ marginBottom: 16 }}>
        <div className="filters-bar" style={{ marginBottom: 0 }}>
          <div className="field field-search">
            <label className="form-label" htmlFor="f-search">Search</label>
            <div style={{ position: "relative" }}>
              <Search
                size={14}
                style={{
                  position: "absolute",
                  left: 10,
                  top: "50%",
                  transform: "translateY(-50%)",
                  color: "var(--text-muted)",
                }}
              />
              <input
                id="f-search"
                className="input"
                style={{ paddingLeft: 32 }}
                placeholder="Search title or description..."
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setPage(1);
                }}
              />
            </div>
          </div>

          <div className="field">
            <label className="form-label" htmlFor="f-type">Type</label>
            <select
              id="f-type"
              className="select"
              value={type}
              onChange={(e) => {
                setType(e.target.value);
                setCategoryId("");
                setPage(1);
              }}
            >
              <option value="">All types</option>
              <option value="expense">Expense</option>
              <option value="income">Income</option>
            </select>
          </div>

          <div className="field">
            <label className="form-label" htmlFor="f-cat">Category</label>
            <select
              id="f-cat"
              className="select"
              value={categoryId}
              onChange={(e) => {
                setCategoryId(e.target.value);
                setPage(1);
              }}
            >
              <option value="">All categories</option>
              {categories
                .filter((c) => !type || c.type === type)
                .map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.type})
                  </option>
                ))}
            </select>
          </div>

          <div className="field">
            <label className="form-label" htmlFor="f-start">From</label>
            <input
              id="f-start"
              type="date"
              className="input"
              value={startDate}
              onChange={(e) => {
                setStartDate(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <div className="field">
            <label className="form-label" htmlFor="f-end">To</label>
            <input
              id="f-end"
              type="date"
              className="input"
              value={endDate}
              onChange={(e) => {
                setEndDate(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <div className="field" style={{ maxWidth: 115 }}>
            <label className="form-label" htmlFor="f-min">Min</label>
            <input
              id="f-min"
              type="number"
              min="0"
              step="0.01"
              className="input"
              placeholder="0.00"
              value={minAmount}
              onChange={(e) => {
                setMinAmount(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <div className="field" style={{ maxWidth: 115 }}>
            <label className="form-label" htmlFor="f-max">Max</label>
            <input
              id="f-max"
              type="number"
              min="0"
              step="0.01"
              className="input"
              placeholder="Any"
              value={maxAmount}
              onChange={(e) => {
                setMaxAmount(e.target.value);
                setPage(1);
              }}
            />
          </div>

          <button type="button" className="btn btn-secondary" onClick={handleResetFilters}>
            Reset
          </button>
        </div>
      </div>

      <div className="card">
        {loading ? (
          <div className="loading-state">Loading transactions...</div>
        ) : items.length === 0 ? (
          <div className="empty-state">
            <h3>No transactions found</h3>
            <p>Adjust your filters or record a new transaction.</p>
            <button
              type="button"
              className="btn btn-primary btn-sm"
              onClick={() => {
                setEditing(null);
                setModalOpen(true);
              }}
            >
              Add transaction
            </button>
          </div>
        ) : (
          <>
            <div className="table-wrap">
              <table className="table">
                <thead>
                  <tr>
                    <th>Title</th>
                    <th>Category</th>
                    <th>Type</th>
                    <th>
                      <button
                        type="button"
                        className="btn-ghost"
                        style={{ padding: 0, fontWeight: 600, fontSize: 12, display: "inline-flex", alignItems: "center", gap: 4 }}
                        onClick={() => toggleSort("date")}
                      >
                        Date <ArrowUpDown size={12} />
                      </button>
                    </th>
                    <th className="text-right">
                      <button
                        type="button"
                        className="btn-ghost"
                        style={{ padding: 0, fontWeight: 600, fontSize: 12, display: "inline-flex", alignItems: "center", gap: 4 }}
                        onClick={() => toggleSort("amount")}
                      >
                        Amount <ArrowUpDown size={12} />
                      </button>
                    </th>
                    <th className="text-right">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((tx) => (
                    <tr key={tx.id}>
                      <td>
                        <div style={{ fontWeight: 500 }}>{tx.title}</div>
                        {tx.description && (
                          <div style={{ fontSize: 12, color: "var(--text-muted)" }}>{tx.description}</div>
                        )}
                      </td>
                      <td>
                        <span className="cat-pill">
                          <span className="cat-dot" style={{ background: tx.category_color }} />
                          {tx.category_name}
                        </span>
                      </td>
                      <td>
                        <span className={`badge ${tx.type === "income" ? "badge-normal" : "badge-neutral"}`}>
                          {tx.type}
                        </span>
                        {tx.is_recurring && (
                          <span className="badge badge-neutral" style={{ marginLeft: 4 }}>
                            {tx.recurrence_interval}
                          </span>
                        )}
                      </td>
                      <td style={{ color: "var(--text-muted)" }}>{formatDate(tx.transaction_date)}</td>
                      <td className={`text-right ${tx.type === "income" ? "amount-income" : "amount-expense"}`}>
                        {tx.type === "income" ? "+" : "-"}
                        {formatCurrency(tx.amount, currency)}
                      </td>
                      <td className="text-right">
                        <button
                          type="button"
                          className="btn-ghost"
                          aria-label={`Edit ${tx.title}`}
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
                          aria-label={`Delete ${tx.title}`}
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

            <div className="pagination">
              <span>
                Showing {items.length} of {total} transaction{total === 1 ? "" : "s"}
              </span>
              <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                >
                  Previous
                </button>
                <span style={{ padding: "0 6px" }}>
                  Page {page} of {totalPages}
                </span>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => p + 1)}
                >
                  Next
                </button>
              </div>
            </div>
          </>
        )}
      </div>

      <TransactionModal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        categories={categories}
        editing={editing}
        onSaved={(_, isEdit) => {
          showToast(isEdit ? "Transaction updated." : "Transaction added.", "success");
          load();
        }}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete transaction"
        message={`Are you sure you want to delete "${deleteTarget?.title}"? This action cannot be undone.`}
        loading={deleting}
        onConfirm={handleDelete}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
