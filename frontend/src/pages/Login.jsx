import { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth.jsx";
import AuthLayout from "../components/AuthLayout.jsx";
import { AlertIcon, ArrowRightIcon, MailIcon } from "../components/Icons.jsx";
import PasswordField from "../components/PasswordField.jsx";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [form, setForm] = useState({ email: "", password: "" });
  const [remember, setRemember] = useState(true);
  const [errors, setErrors] = useState({});
  const [error, setError] = useState(null);
  const [unverifiedEmail, setUnverifiedEmail] = useState("");
  const [resending, setResending] = useState(false);
  const [resent, setResent] = useState("");
  const [cooldown, setCooldown] = useState(0);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (cooldown <= 0) return undefined;
    const timer = setTimeout(() => setCooldown((current) => Math.max(0, current - 1)), 1000);
    return () => clearTimeout(timer);
  }, [cooldown]);

  const set = (key) => (event) => {
    setForm((current) => ({ ...current, [key]: event.target.value }));
    setErrors((current) => ({ ...current, [key]: undefined }));
    setError(null);
  };

  const validate = () => {
    const next = {};
    if (!form.email.trim()) next.email = "Enter your email address.";
    else if (!EMAIL_RE.test(form.email.trim())) next.email = "Enter a valid email address.";
    if (!form.password) next.password = "Enter your password.";
    setErrors(next);
    return Object.keys(next).length === 0;
  };

  const submit = async (event) => {
    event.preventDefault();
    if (!validate()) return;
    setBusy(true);
    setError(null);
    setUnverifiedEmail("");
    setResent("");
    try {
      await login(form.email.trim(), form.password, remember);
      navigate(location.state?.from || "/", { replace: true });
    } catch (err) {
      setError(err);
      if (err.code === "email_not_verified") setUnverifiedEmail(form.email.trim());
    } finally {
      setBusy(false);
    }
  };

  const resend = async () => {
    if (!unverifiedEmail) return;
    setResending(true);
    setError(null);
    setResent("");
    try {
      await api.resendOtp(unverifiedEmail);
      setResent("If your account still needs verification, a new code has been sent. Check your inbox.");
      setCooldown(60);
    } catch (err) {
      setError(err);
      if (err.retryAfter) setCooldown(err.retryAfter);
    } finally {
      setResending(false);
    }
  };

  return (
    <AuthLayout>
      <header className="auth-card-head">
        <span className="auth-eyebrow">Welcome back</span>
        <h1 className="auth-title">Sign in to your studio</h1>
        <p className="auth-subtitle">
          Pick up where you left off and keep your launch teasers moving.
        </p>
      </header>

      <form className="auth-form" onSubmit={submit} noValidate>
        <div className="auth-field">
          <label className="auth-label" htmlFor="login-email">Email address</label>
          <input
            id="login-email"
            className="auth-input"
            type="email"
            value={form.email}
            onChange={set("email")}
            autoComplete="email"
            placeholder="you@company.com"
            aria-invalid={errors.email ? "true" : undefined}
            aria-describedby={errors.email ? "login-email-error" : undefined}
          />
          {errors.email && <p className="field-err" id="login-email-error">{errors.email}</p>}
        </div>

        <PasswordField
          id="login-password"
          value={form.password}
          onChange={set("password")}
          autoComplete="current-password"
          placeholder="Enter your password"
          error={errors.password}
        />

        <div className="auth-meta-row">
          <label className="auth-check">
            <input
              type="checkbox"
              checked={remember}
              onChange={(event) => setRemember(event.target.checked)}
            />
            <span>Remember me</span>
          </label>
          <Link className="auth-text-link" to="/forgot-password">Forgot password?</Link>
        </div>

        {unverifiedEmail && (
          <div className="auth-alert auth-alert-warn" role="status">
            <MailIcon size={20} />
            <div>
              <strong>Email verification required</strong>
              <p>
                Enter the 6-digit verification code for <b>{unverifiedEmail}</b> before
                signing in. Need a new code? Resend it below.
              </p>
              <div className="auth-alert-actions">
                <button
                  type="button"
                  className="auth-inline-btn"
                  onClick={resend}
                  disabled={resending || cooldown > 0}
                >
                  {resending
                    ? "Sending…"
                    : cooldown > 0
                      ? `Resend available in ${cooldown}s`
                      : "Resend verification code"}
                </button>
                <button
                  type="button"
                  className="auth-inline-btn"
                  onClick={() => navigate(`/register?verify=1&email=${encodeURIComponent(unverifiedEmail)}`)}
                >
                  Enter verification code
                </button>
              </div>
              {resent && <p className="auth-inline-success">{resent}</p>}
            </div>
          </div>
        )}

        {error && (!unverifiedEmail || error.code !== "email_not_verified") && (
          <div
            className={`auth-alert ${
              error.code === "resend_cooldown" ? "auth-alert-warn" : "auth-alert-error"
            }`}
            role="alert"
          >
            <AlertIcon size={20} />
            <div>{error.message}</div>
          </div>
        )}

        <button className="auth-btn" type="submit" disabled={busy}>
          {busy ? <><span className="auth-spinner" /> Signing in…</> : <>Sign in <ArrowRightIcon size={17} /></>}
        </button>
      </form>

      <p className="auth-switch">
        New to V2I Teaser Studio? <Link to="/register">Create an account</Link>
      </p>
    </AuthLayout>
  );
}
