import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import AuthLayout from "../components/AuthLayout.jsx";
import PasswordField, { isStrongPassword } from "../components/PasswordField.jsx";
import {
  AlertIcon,
  ArrowRightIcon,
  CheckIcon,
  MailIcon,
  ShieldIcon,
} from "../components/Icons.jsx";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const OTP_LENGTH = 6;
const RESEND_SECONDS = 30;

export default function ForgotPassword() {
  const navigate = useNavigate();
  const otpRefs = useRef([]);

  const [step, setStep] = useState("email"); // email | otp | password | success
  const [email, setEmail] = useState("");
  const [otp, setOtp] = useState(() => Array(OTP_LENGTH).fill(""));
  const [fieldError, setFieldError] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const [resendBusy, setResendBusy] = useState(false);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [notice, setNotice] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [passwordError, setPasswordError] = useState("");

  /* Focus the first OTP box when the OTP step opens. */
  useEffect(() => {
    if (step !== "otp") return undefined;
    const timer = setTimeout(() => otpRefs.current[0]?.focus(), 60);
    return () => clearTimeout(timer);
  }, [step]);

  /* Resend cooldown ticker. */
  useEffect(() => {
    if (resendCooldown <= 0) return undefined;
    const timer = setInterval(
      () => setResendCooldown((value) => Math.max(0, value - 1)),
      1000
    );
    return () => clearInterval(timer);
  }, [resendCooldown]);

  const resetFeedback = () => {
    setFieldError("");
    setError(null);
    setNotice("");
  };

  /* ------------------------------- email step ------------------------------ */
  const handleEmailSubmit = async (event) => {
    event.preventDefault();
    resetFeedback();
    const value = email.trim();
    if (!value) { setFieldError("Enter your email address."); return; }
    if (!EMAIL_RE.test(value)) { setFieldError("Enter a valid email address."); return; }

    setBusy(true);
    try {
      await api.forgotPassword(value);
      setOtp(Array(OTP_LENGTH).fill(""));
      setResendCooldown(RESEND_SECONDS);
      setStep("otp");
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  /* -------------------------------- otp step ------------------------------- */
  const setOtpDigit = (index) => (event) => {
    const digits = event.target.value.replace(/\D/g, "");
    if (!digits) {
      setOtp((current) => current.map((digit, pos) => (pos === index ? "" : digit)));
      return;
    }
    setOtp((current) => {
      const next = [...current];
      digits
        .slice(0, OTP_LENGTH - index)
        .split("")
        .forEach((digit, offset) => { next[index + offset] = digit; });
      return next;
    });
    const nextIndex = Math.min(index + digits.length, OTP_LENGTH - 1);
    otpRefs.current[nextIndex]?.focus();
  };

  const keyOtp = (index) => (event) => {
    if (event.key === "Backspace" && !otp[index] && index > 0) {
      event.preventDefault();
      otpRefs.current[index - 1]?.focus();
      otpRefs.current[index - 1]?.select();
    } else if (event.key === "ArrowLeft" && index > 0) {
      event.preventDefault();
      otpRefs.current[index - 1]?.focus();
    } else if (event.key === "ArrowRight" && index < OTP_LENGTH - 1) {
      event.preventDefault();
      otpRefs.current[index + 1]?.focus();
    }
  };

  const pasteOtp = (event) => {
    event.preventDefault();
    const digits = (event.clipboardData?.getData("text") || "")
      .replace(/\D/g, "")
      .slice(0, OTP_LENGTH);
    if (!digits) return;
    const next = Array(OTP_LENGTH).fill("");
    digits.split("").forEach((digit, i) => { next[i] = digit; });
    setOtp(next);
    otpRefs.current[Math.min(digits.length, OTP_LENGTH - 1)]?.focus();
  };

  const handleOtpSubmit = async (event) => {
    event.preventDefault();
    resetFeedback();
    const code = otp.join("");
    if (!/^\d{6}$/.test(code)) {
      setFieldError("Enter the 6-digit code from your email.");
      return;
    }

    setBusy(true);
    try {
      const result = await api.verifyPasswordResetOtp(email.trim(), code);
      if (result?.already_verified) {
        setStep("password");
      } else {
        setFieldError("Invalid or expired verification code. Please request a new code.");
        setOtp(Array(OTP_LENGTH).fill(""));
        otpRefs.current[0]?.focus();
      }
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  const resendCode = async () => {
    if (resendCooldown > 0) return;
    resetFeedback();
    setResendBusy(true);
    try {
      await api.forgotPassword(email.trim());
      setOtp(Array(OTP_LENGTH).fill(""));
      setResendCooldown(RESEND_SECONDS);
      setNotice("A new 6-digit code is on its way. Check your inbox and spam folder.");
      otpRefs.current[0]?.focus();
    } catch (err) {
      setError(err);
    } finally {
      setResendBusy(false);
    }
  };

  const backToEmail = () => {
    resetFeedback();
    setOtp(Array(OTP_LENGTH).fill(""));
    setResendCooldown(0);
    setStep("email");
  };

  /* ------------------------------ password step ---------------------------- */
  const handlePasswordSubmit = async (event) => {
    event.preventDefault();
    setPasswordError("");
    setError(null);

    if (!password) { setPasswordError("Enter a new password."); return; }
    if (!isStrongPassword(password)) {
      setPasswordError(
        "Use at least 12 characters with upper and lower case letters, a number and a special character."
      );
      return;
    }
    if (password !== confirm) { setPasswordError("Passwords do not match."); return; }

    setBusy(true);
    try {
      await api.resetPasswordByOtp(email.trim(), otp.join(""), password);
      setStep("success");
    } catch (err) {
      if (
        err.code === "invalid_verification_code" ||
        err.code === "otp_expired" ||
        err.code === "otp_used" ||
        err.code === "otp_not_found"
      ) {
        setOtp(Array(OTP_LENGTH).fill(""));
        setFieldError("Your code is no longer valid. Please request a new one.");
        setStep("otp");
      } else {
        setError(err);
      }
    } finally {
      setBusy(false);
    }
  };

  /* -------------------------------- success -------------------------------- */
  if (step === "success") {
    return (
      <AuthLayout>
        <div className="auth-state">
          <div className="auth-status-icon auth-status-icon-ok">
            <CheckIcon size={34} />
          </div>
          <span className="auth-eyebrow">Password updated</span>
          <h1 className="auth-title">Password reset successfully</h1>
          <p className="auth-subtitle">
            Your password has been changed. You can now sign in with your new
            password.
          </p>
          <button
            type="button"
            className="auth-btn"
            onClick={() => navigate("/login")}
          >
            Back to Login
          </button>
        </div>
      </AuthLayout>
    );
  }

  /* --------------------------------- render -------------------------------- */
  return (
    <AuthLayout wide={step === "otp"}>
      {step === "email" && (
        <>
          <header className="auth-card-head">
            <span className="auth-eyebrow">Account recovery</span>
            <h1 className="auth-title">Forgot your password?</h1>
            <p className="auth-subtitle">
              Enter the email address linked to your account and we will send you
              a secure 6-digit verification code.
            </p>
          </header>

          <form className="auth-form" onSubmit={handleEmailSubmit} noValidate>
            <div className="auth-field">
              <label className="auth-label" htmlFor="forgot-email">Email address</label>
              <input
                id="forgot-email"
                className="auth-input"
                type="email"
                value={email}
                onChange={(event) => {
                  setEmail(event.target.value);
                  setFieldError("");
                  setError(null);
                }}
                autoComplete="email"
                placeholder="you@company.com"
                aria-invalid={fieldError ? "true" : undefined}
                aria-describedby={fieldError ? "forgot-email-error" : undefined}
              />
              {fieldError && (
                <p className="field-err" id="forgot-email-error">{fieldError}</p>
              )}
            </div>

            {error && (
              <div className="auth-alert auth-alert-error" role="alert">
                <AlertIcon size={20} />
                <div>{error.message}</div>
              </div>
            )}

            <button className="auth-btn" type="submit" disabled={busy}>
              {busy ? (
                <><span className="auth-spinner" /> Sending code…</>
              ) : (
                <>Send verification code <ArrowRightIcon size={17} /></>
              )}
            </button>
          </form>

          <div className="auth-security-note">
            <ShieldIcon size={17} />
            <span>Verification codes are single-use and expire automatically.</span>
          </div>

          <p className="auth-switch">
            Remembered your password? <Link to="/login">Back to Login</Link>
          </p>
        </>
      )}

      {step === "otp" && (
        <div className="auth-state">
          <div className="auth-status-icon auth-status-icon-mail">
            <MailIcon size={32} />
          </div>
          <span className="auth-eyebrow">Check your inbox</span>
          <h1 className="auth-title">Enter your reset code</h1>
          <p className="auth-subtitle">
            If an account exists for{" "}
            <b className="auth-inline-strong">{email.trim()}</b>, we sent a
            6-digit verification code. Enter it below to choose a new password.
          </p>

          <form className="auth-form auth-otp-form" onSubmit={handleOtpSubmit} noValidate>
            <div className="otp-field">
              <label className="auth-label" htmlFor="reset-otp-0">Verification code</label>
              <div className="otp-inputs" role="group" aria-label="6-digit verification code">
                {otp.map((digit, index) => (
                  <input
                    key={index}
                    id={`reset-otp-${index}`}
                    ref={(element) => { otpRefs.current[index] = element; }}
                    className="otp-input"
                    type="text"
                    inputMode="numeric"
                    pattern="[0-9]*"
                    maxLength={1}
                    autoComplete={index === 0 ? "one-time-code" : "off"}
                    value={digit}
                    onChange={setOtpDigit(index)}
                    onKeyDown={keyOtp(index)}
                    onPaste={pasteOtp}
                    onFocus={(event) => event.target.select()}
                    aria-label={`Verification code digit ${index + 1}`}
                  />
                ))}
              </div>
              <p className="auth-hint">
                The code expires after a short time and can be used only once.
              </p>
            </div>

            {fieldError && <p className="field-err">{fieldError}</p>}
            {error && (
              <div className="auth-alert auth-alert-error" role="alert">
                <AlertIcon size={20} />
                <div>{error.message}</div>
              </div>
            )}
            {notice && (
              <div className="auth-alert auth-alert-success" role="status">
                {notice}
              </div>
            )}

            <button
              className="auth-btn"
              type="submit"
              disabled={busy || !otp.every(Boolean)}
            >
              {busy ? (
                <><span className="auth-spinner" /> Verifying…</>
              ) : (
                <>Verify code <ArrowRightIcon size={17} /></>
              )}
            </button>
            <button
              className="auth-btn auth-btn-secondary"
              type="button"
              onClick={resendCode}
              disabled={resendBusy || resendCooldown > 0}
            >
              {resendBusy ? (
                <><span className="auth-spinner auth-spinner-dark" /> Sending…</>
              ) : resendCooldown > 0 ? (
                `Resend code in ${resendCooldown}s`
              ) : (
                "Resend verification code"
              )}
            </button>
          </form>

          <p className="auth-switch">
            <a
              href="#forgot-email"
              onClick={(event) => { event.preventDefault(); backToEmail(); }}
            >
              Use a different email
            </a>
            <Link to="/login">Back to Login</Link>
          </p>
        </div>
      )}

      {step === "password" && (
        <>
          <header className="auth-card-head">
            <span className="auth-eyebrow">Set new password</span>
            <h1 className="auth-title">Create a new password</h1>
            <p className="auth-subtitle">
              Your code was verified. Choose a new password for{" "}
              <b className="auth-inline-strong">{email.trim()}</b>.
            </p>
          </header>

          <form className="auth-form" onSubmit={handlePasswordSubmit} noValidate>
            <PasswordField
              id="reset-password"
              label="New password"
              value={password}
              onChange={(event) => {
                setPassword(event.target.value);
                setPasswordError("");
              }}
              autoComplete="new-password"
              placeholder="Create a strong password"
              error={passwordError}
              strength
            />
            <PasswordField
              id="reset-confirm"
              label="Confirm new password"
              value={confirm}
              onChange={(event) => {
                setConfirm(event.target.value);
                setPasswordError("");
              }}
              autoComplete="new-password"
              placeholder="Re-enter your new password"
            />

            {passwordError && (
              <div className="auth-alert auth-alert-error" role="alert">
                <AlertIcon size={20} />
                <div>{passwordError}</div>
              </div>
            )}
            {error && (
              <div className="auth-alert auth-alert-error" role="alert">
                <AlertIcon size={20} />
                <div>{error.message}</div>
              </div>
            )}

            <button className="auth-btn" type="submit" disabled={busy}>
              {busy ? (
                <><span className="auth-spinner" /> Updating password…</>
              ) : (
                "Update Password"
              )}
            </button>
          </form>

          <p className="auth-switch">
            <Link to="/forgot-password">Request a new code</Link>
            <Link to="/login">Back to Login</Link>
          </p>
        </>
      )}
    </AuthLayout>
  );
}
