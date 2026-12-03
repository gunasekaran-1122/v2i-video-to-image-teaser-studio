import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api, setTokens } from "../api";
import AuthLayout from "../components/AuthLayout.jsx";
import { AlertIcon, CheckIcon, LockIcon } from "../components/Icons.jsx";
import PasswordField, { isStrongPassword, passwordChecks } from "../components/PasswordField.jsx";

const TOKEN_ERRORS = new Set([
  "invalid_reset_token",
  "reset_token_expired",
  "reset_token_used",
]);

export default function ResetPassword() {
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [form, setForm] = useState({ password: "", confirm: "" });
  const [errors, setErrors] = useState({});
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [invalid, setInvalid] = useState(!token);
  const [invalidMessage, setInvalidMessage] = useState(
    token ? "" : "This password reset link is missing its security token. Request a new link to continue.",
  );

  const set = (key) => (event) => {
    setForm((current) => ({ ...current, [key]: event.target.value }));
    setErrors((current) => ({ ...current, [key]: undefined }));
    setError(null);
  };

  const validate = () => {
    const next = {};
    const checks = passwordChecks(form.password);
    if (!isStrongPassword(form.password)) {
      next.password = `Password needs ${checks.filter((c) => !c.ok).map((c) => c.label.toLowerCase()).join(", ")}.`;
    }
    if (!form.confirm) next.confirm = "Confirm your new password.";
    else if (form.confirm !== form.password) next.confirm = "Passwords do not match.";
    setErrors(next);
    return Object.keys(next).length === 0;
  };

  const submit = async (event) => {
    event.preventDefault();
    if (!validate()) return;
    setBusy(true);
    setError(null);
    try {
      await api.resetPassword(token, form.password);
      setTokens(null);
      window.dispatchEvent(new Event("v2i-logout"));
      setDone(true);
    } catch (err) {
      if (TOKEN_ERRORS.has(err.code)) {
        setInvalidMessage(err.message);
        setInvalid(true);
      } else {
        setError(err);
      }
    } finally {
      setBusy(false);
    }
  };

  if (done) {
    return (
      <AuthLayout>
        <div className="auth-state">
          <div className="auth-status-icon auth-status-icon-ok"><CheckIcon size={34} /></div>
          <span className="auth-eyebrow">Password updated</span>
          <h1 className="auth-title">Password Reset Successfully</h1>
          <p className="auth-subtitle">
            Your password has been changed and any previous sessions have been
            signed out. Sign in with your new password to continue.
          </p>
          <Link className="auth-btn" to="/login">Back to Login</Link>
        </div>
      </AuthLayout>
    );
  }

  if (invalid) {
    return (
      <AuthLayout>
        <div className="auth-state">
          <div className="auth-status-icon auth-status-icon-err"><AlertIcon size={32} /></div>
          <span className="auth-eyebrow">Reset link unavailable</span>
          <h1 className="auth-title">This reset link can&apos;t be used</h1>
          <p className="auth-subtitle">
            {invalidMessage || "This password reset link is invalid or has expired."}
          </p>
          <Link className="auth-btn" to="/forgot-password">Request a new reset link</Link>
          <Link className="auth-btn auth-btn-ghost" to="/login">Back to Login</Link>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout>
      <header className="auth-card-head">
        <span className="auth-eyebrow">Choose a new password</span>
        <h1 className="auth-title">Reset your password</h1>
        <p className="auth-subtitle">
          Create a strong password you have not used before. You will use it the
          next time you sign in.
        </p>
      </header>

      <div className="auth-note auth-note-lock">
        <LockIcon size={17} />
        <span>This reset link is single-use and expires automatically.</span>
      </div>

      <form className="auth-form" onSubmit={submit} noValidate>
        <PasswordField
          id="reset-password"
          label="New password"
          value={form.password}
          onChange={set("password")}
          autoComplete="new-password"
          placeholder="Create a strong password"
          error={errors.password}
          strength
        />
        <PasswordField
          id="reset-confirm"
          label="Confirm new password"
          value={form.confirm}
          onChange={set("confirm")}
          autoComplete="new-password"
          placeholder="Re-enter your new password"
          error={errors.confirm}
        />

        {error && (
          <div className="auth-alert auth-alert-error" role="alert">
            <AlertIcon size={20} />
            <div>{error.message}</div>
          </div>
        )}

        <button className="auth-btn" type="submit" disabled={busy}>
          {busy ? <><span className="auth-spinner" /> Resetting password…</> : "Reset Password"}
        </button>
      </form>

      <p className="auth-switch">
        <Link to="/login">Back to Login</Link>
      </p>
    </AuthLayout>
  );
}
