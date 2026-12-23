import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../services/api";

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [devToken, setDevToken] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setMessage("");
    setDevToken("");
    setSubmitting(true);
    try {
      const res = await api.forgotPassword(email.trim());
      setMessage(res.message);
      if (res.dev_reset_token) {
        setDevToken(res.dev_reset_token);
      }
    } catch (err) {
      setError(err.message || "Request failed.");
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
        <h1 className="auth-title">Reset password</h1>
        <p className="auth-subtitle">Enter your email address to request a password reset link.</p>

        {error && <div className="alert alert-danger">{error}</div>}
        {message && (
          <div className="alert alert-success">
            <div>
              <div>{message}</div>
              {devToken && (
                <div style={{ marginTop: 8, fontSize: 12 }}>
                  Development mode token:{" "}
                  <Link
                    to={`/reset-password?token=${encodeURIComponent(devToken)}`}
                    style={{ textDecoration: "underline", fontWeight: 600 }}
                  >
                    Continue to reset password
                  </Link>
                </div>
              )}
            </div>
          </div>
        )}

        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label" htmlFor="fp-email">Email address</label>
            <input
              id="fp-email"
              type="email"
              required
              className="input"
              placeholder="you@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </div>
          <button type="submit" className="btn btn-primary btn-full" disabled={submitting}>
            {submitting ? "Sending..." : "Send reset instructions"}
          </button>
        </form>

        <div className="auth-footer">
          <Link to="/login">Back to sign in</Link>
        </div>
      </div>
    </div>
  );
}
