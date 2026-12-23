import { useCallback, useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { api } from "../services/api";
import { useAuth } from "../hooks/useAuth";
import { useToast } from "../hooks/useToast";
import { CURRENCY_OPTIONS, formatDateTime } from "../utils/format";

export function SettingsPage() {
  const { user, refreshUser } = useAuth();
  const { showToast } = useToast();

  // Profile form
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [currencyCode, setCurrencyCode] = useState(user?.preference?.currency_code || "USD");
  const [threshold, setThreshold] = useState(String(user?.preference?.budget_warning_threshold || 80));
  const [savingProfile, setSavingProfile] = useState(false);

  // Password form
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [savingPassword, setSavingPassword] = useState(false);

  // Categories
  const [categories, setCategories] = useState([]);
  const [newCatName, setNewCatName] = useState("");
  const [newCatType, setNewCatType] = useState("expense");
  const [newCatColor, setNewCatColor] = useState("#0F766E");

  // Active sessions
  const [sessions, setSessions] = useState([]);

  const loadAux = useCallback(async () => {
    try {
      const [cats, sess] = await Promise.all([api.listCategories(), api.listSessions()]);
      setCategories(cats);
      setSessions(sess);
    } catch {
      // ignore transient errors
    }
  }, []);

  useEffect(() => {
    loadAux();
  }, [loadAux]);

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      await api.updateProfile({
        full_name: fullName.trim(),
        currency_code: currencyCode,
        budget_warning_threshold: Number(threshold),
      });
      await refreshUser();
      showToast("Profile preferences saved.", "success");
    } catch (err) {
      showToast(err.message || "Could not update profile.", "error");
    } finally {
      setSavingProfile(false);
    }
  };

  const handleChangePassword = async (e) => {
    e.preventDefault();
    setSavingPassword(true);
    try {
      const res = await api.changePassword(currentPassword, newPassword);
      setCurrentPassword("");
      setNewPassword("");
      showToast(res.message, "success");
      loadAux();
    } catch (err) {
      showToast(err.message || "Could not change password.", "error");
    } finally {
      setSavingPassword(false);
    }
  };

  const handleAddCategory = async (e) => {
    e.preventDefault();
    if (!newCatName.trim()) return;
    try {
      await api.createCategory({
        name: newCatName.trim(),
        type: newCatType,
        color: newCatColor,
      });
      setNewCatName("");
      showToast("Category created.", "success");
      loadAux();
    } catch (err) {
      showToast(err.message || "Could not create category.", "error");
    }
  };

  const handleDeleteCategory = async (id) => {
    try {
      await api.deleteCategory(id);
      showToast("Category deleted.", "success");
      loadAux();
    } catch (err) {
      showToast(err.message || "Category could not be deleted.", "error");
    }
  };

  const handleRevokeSession = async (id) => {
    try {
      await api.revokeSession(id);
      showToast("Session revoked.", "success");
      loadAux();
    } catch (err) {
      showToast(err.message || "Could not revoke session.", "error");
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Profile &amp; Settings</h1>
          <p className="page-subtitle">Manage account preferences, security, custom categories, and active sessions.</p>
        </div>
      </div>

      <div className="grid-2">
        <div className="card">
          <h2 className="card-title" style={{ marginBottom: 14 }}>Profile Preferences</h2>
          <form onSubmit={handleSaveProfile}>
            <div className="form-group">
              <label className="form-label" htmlFor="set-name">Full name</label>
              <input
                id="set-name"
                className="input"
                required
                minLength={2}
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
              />
            </div>
            <div className="form-row">
              <div className="form-group">
                <label className="form-label" htmlFor="set-curr">Default currency</label>
                <select
                  id="set-curr"
                  className="select"
                  value={currencyCode}
                  onChange={(e) => setCurrencyCode(e.target.value)}
                >
                  {CURRENCY_OPTIONS.map((c) => (
                    <option key={c} value={c}>{c}</option>
                  ))}
                </select>
              </div>
              <div className="form-group">
                <label className="form-label" htmlFor="set-thr">Default warning (%)</label>
                <input
                  id="set-thr"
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
            <button type="submit" className="btn btn-primary" disabled={savingProfile}>
              {savingProfile ? "Saving..." : "Save preferences"}
            </button>
          </form>
        </div>

        <div className="card">
          <h2 className="card-title" style={{ marginBottom: 14 }}>Change Password</h2>
          <form onSubmit={handleChangePassword}>
            <div className="form-group">
              <label className="form-label" htmlFor="pw-cur">Current password</label>
              <input
                id="pw-cur"
                type="password"
                required
                className="input"
                value={currentPassword}
                onChange={(e) => setCurrentPassword(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="pw-new">New password</label>
              <input
                id="pw-new"
                type="password"
                required
                minLength={10}
                className="input"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
              />
              <span className="form-hint">
                Min 10 characters with upper, lower, number, and symbol.
              </span>
            </div>
            <button type="submit" className="btn btn-primary" disabled={savingPassword}>
              {savingPassword ? "Updating..." : "Update password"}
            </button>
          </form>
        </div>
      </div>

      <div className="card" style={{ marginBottom: 18 }}>
        <h2 className="card-title" style={{ marginBottom: 14 }}>Custom Categories</h2>
        <form onSubmit={handleAddCategory} className="filters-bar">
          <div className="field">
            <label className="form-label" htmlFor="cat-name">Name</label>
            <input
              id="cat-name"
              className="input"
              placeholder="e.g., Subscriptions"
              value={newCatName}
              onChange={(e) => setNewCatName(e.target.value)}
            />
          </div>
          <div className="field" style={{ maxWidth: 140 }}>
            <label className="form-label" htmlFor="cat-type">Type</label>
            <select
              id="cat-type"
              className="select"
              value={newCatType}
              onChange={(e) => setNewCatType(e.target.value)}
            >
              <option value="expense">Expense</option>
              <option value="income">Income</option>
            </select>
          </div>
          <div className="field" style={{ maxWidth: 90 }}>
            <label className="form-label" htmlFor="cat-color">Color</label>
            <input
              id="cat-color"
              type="color"
              className="input"
              style={{ padding: 2, height: 37 }}
              value={newCatColor}
              onChange={(e) => setNewCatColor(e.target.value)}
            />
          </div>
          <button type="submit" className="btn btn-primary">
            <Plus size={14} /> Add
          </button>
        </form>

        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Category</th>
                <th>Type</th>
                <th className="text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {categories.map((c) => (
                <tr key={c.id}>
                  <td>
                    <span className="cat-pill">
                      <span className="cat-dot" style={{ background: c.color }} />
                      <strong style={{ color: "var(--text)", fontWeight: 500 }}>{c.name}</strong>
                    </span>
                  </td>
                  <td>
                    <span className={`badge ${c.type === "income" ? "badge-normal" : "badge-neutral"}`}>
                      {c.type}
                    </span>
                  </td>
                  <td className="text-right">
                    <button
                      type="button"
                      className="btn-ghost"
                      aria-label={`Delete ${c.name}`}
                      onClick={() => handleDeleteCategory(c.id)}
                    >
                      <Trash2 size={14} color="var(--danger)" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <h2 className="card-title" style={{ marginBottom: 14 }}>Active Sessions</h2>
        <div className="table-wrap">
          <table className="table">
            <thead>
              <tr>
                <th>Device / Agent</th>
                <th>IP Address</th>
                <th>Last Active</th>
                <th className="text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {sessions.map((s) => (
                <tr key={s.id}>
                  <td style={{ maxWidth: 320, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {s.user_agent || "Browser session"}{" "}
                    {s.is_current && <span className="badge badge-normal">Current</span>}
                  </td>
                  <td style={{ color: "var(--text-muted)" }}>{s.ip_address || "—"}</td>
                  <td style={{ color: "var(--text-muted)" }}>{formatDateTime(s.last_seen_at)}</td>
                  <td className="text-right">
                    {!s.is_current && (
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => handleRevokeSession(s.id)}
                      >
                        Revoke
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
