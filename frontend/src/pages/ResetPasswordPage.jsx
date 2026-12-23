import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../services/api";
import { useToast } from "../hooks/useToast";

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const { showToast } = useToast();

  const [token, setToken] = useState(params.get("token") || "");
  const [newPassword, setNewPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    if (newPassword !== confirm) return setError("Passwords do not match.");
    setSubmitting(true);
    try {
      await api.resetPassword(token.trim(), newPassword);
      showToast("Password updated. Please sign in.", "success");
      navigate("/login", { replace: true });
    } catch (err) {
      setError(err.message || "Could not reset password.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-brand">
          <span className="brand-mark">L</span>
          <span>Ledgera</span>
        </div>
        <h1 className="auth-title">Set new password</h1>
        <p className="auth-subtitle">All existing sessions will be signed out after reset.</p>

        {error && <div className="alert alert-danger">{error}</div>}

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label" htmlFor="rp-token">Reset token</label>
            <input
              id="rp-token"
              type="text"
              required
              className="input"
              value={token}
              onChange={(e) => setToken(e.target.value)}
            />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="rp-pass">New password</label>
            <input
              id="rp-pass"
              type="password"
              required
              className="input"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
            />
            <span className="form-hint">
              Min 10 characters with upper, lower, number, and symbol.
            </span>
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="rp-confirm">Confirm new password</label>
            <input
              id="rp-confirm"
              type="password"
              required
              className="input"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
            />
          </div>
          <button type="submit" className="btn btn-primary btn-full" disabled={submitting}>
            {submitting ? "Updating..." : "Update password"}
          </button>
        </form>

        <div className="auth-footer">
          <Link to="/login">Back to sign in</Link>
        </div>
      </div>
    </div>
  );
}
