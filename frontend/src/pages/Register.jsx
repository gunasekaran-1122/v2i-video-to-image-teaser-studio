import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth.jsx";
import AuthLayout from "../components/AuthLayout.jsx";
import {
  AlertIcon,
  ArrowRightIcon,
  CheckIcon,
  MailIcon,
  UploadIcon,
  UserIcon,
} from "../components/Icons.jsx";
import PasswordField, { PasswordStrength, isStrongPassword, passwordChecks } from "../components/PasswordField.jsx";
import { validatePhotoFile } from "../photo.js";

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const OTP_LENGTH = 6;
const RESEND_SECONDS = 60;

function formatCountdown(seconds) {
  const minutes = Math.floor(seconds / 60);
  const rest = String(seconds % 60).padStart(2, "0");
  return `${minutes}:${rest}`;
}

export default function Register() {
  const { register } = useAuth();
  const [params] = useSearchParams();
  const emailParam = (params.get("email") || "").trim();
  const verifyMode = params.get("verify") === "1" && EMAIL_RE.test(emailParam);

  const fileInput = useRef(null);
  const otpRefs = useRef([]);
  const [step, setStep] = useState(verifyMode ? "otp" : "form");
  const [form, setForm] = useState({ full_name: "", email: verifyMode ? emailParam : "", password: "", confirm: "" });
  const [photo, setPhoto] = useState(null);
  const [preview, setPreview] = useState("");
  const [errors, setErrors] = useState({});
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const [registeredEmail, setRegisteredEmail] = useState(verifyMode ? emailParam : "");
  const [otp, setOtp] = useState(() => Array(OTP_LENGTH).fill(""));
  const [otpError, setOtpError] = useState(null);
  const [otpMessage, setOtpMessage] = useState("");
  const [verifying, setVerifying] = useState(false);
  const [resending, setResending] = useState(false);
  const [cooldown, setCooldown] = useState(0);
  const [successMessage, setSuccessMessage] = useState("");

  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview); }, [preview]);

  useEffect(() => {
    if (step !== "otp") return undefined;
    const timer = setTimeout(() => otpRefs.current[0]?.focus(), 60);
    return () => clearTimeout(timer);
  }, [step]);

  useEffect(() => {
    if (cooldown <= 0) return undefined;
    const timer = setTimeout(() => setCooldown((current) => Math.max(0, current - 1)), 1000);
    return () => clearTimeout(timer);
  }, [cooldown]);

  const checks = useMemo(() => passwordChecks(form.password), [form.password]);

  const set = (key) => (event) => {
    setForm((current) => ({ ...current, [key]: event.target.value }));
    setErrors((current) => ({ ...current, [key]: undefined }));
    setError(null);
  };

  const choosePhoto = (event) => {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setErrors((current) => ({ ...current, photo: undefined }));
    const problem = validatePhotoFile(file);
    if (problem) {
      setErrors((current) => ({ ...current, photo: problem }));
      return;
    }
    if (preview) URL.revokeObjectURL(preview);
    setPhoto(file);
    setPreview(URL.createObjectURL(file));
  };

  const removePhoto = () => {
    if (preview) URL.revokeObjectURL(preview);
    setPhoto(null);
    setPreview("");
    if (fileInput.current) fileInput.current.value = "";
  };

  const validate = () => {
    const next = {};
    if (form.full_name.trim().length < 2) next.full_name = "Enter your full name.";
    if (!form.email.trim()) next.email = "Enter your email address.";
    else if (!EMAIL_RE.test(form.email.trim())) next.email = "Enter a valid email address.";
    if (!isStrongPassword(form.password)) {
      const missing = checks.filter((check) => !check.ok).map((check) => check.label.toLowerCase());
      next.password = `Password needs ${missing.join(", ")}.`;
    }
    if (!form.confirm) next.confirm = "Confirm your password.";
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
      const payload = new FormData();
      payload.append("full_name", form.full_name.trim());
      payload.append("email", form.email.trim());
      payload.append("password", form.password);
      if (photo) payload.append("profile_photo", photo);
      await register(payload);
      setRegisteredEmail(form.email.trim());
      setOtp(Array(OTP_LENGTH).fill(""));
      setOtpError(null);
      setOtpMessage("");
      setSuccessMessage("");
      setCooldown(RESEND_SECONDS);
      setStep("otp");
    } catch (err) {
      setError(err);
      if (err.code === "email_already_registered") {
        setErrors((current) => ({ ...current, email: "An account with this email already exists." }));
      }
    } finally {
      setBusy(false);
    }
  };

  const changeOtp = (index) => (event) => {
    const digits = event.target.value.replace(/\D/g, "");
    setOtpError(null);
    if (!digits) {
      setOtp((current) => current.map((digit, position) => (position === index ? "" : digit)));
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
    const digits = (event.clipboardData?.getData("text") || "").replace(/\D/g, "").slice(0, OTP_LENGTH);
    if (!digits) return;
    const next = Array(OTP_LENGTH).fill("");
    digits.split("").forEach((digit, index) => { next[index] = digit; });
    setOtp(next);
    setOtpError(null);
    otpRefs.current[Math.min(digits.length, OTP_LENGTH - 1)]?.focus();
  };

  const verifyCode = async (event) => {
    event.preventDefault();
    const code = otp.join("");
    if (!/^\d{6}$/.test(code)) {
      setOtpError(new Error("Enter the 6-digit code from your email."));
      otpRefs.current[0]?.focus();
      return;
    }
    setVerifying(true);
    setOtpError(null);
    setOtpMessage("");
    try {
      const result = await api.verifyOtp(registeredEmail, code);
      setSuccessMessage(result.message || "Your email address has been verified successfully.");
      setStep("success");
    } catch (err) {
      setOtpError(err);
      if (err.retryAfter) setCooldown(err.retryAfter);
      if ([
        "invalid_verification_code",
        "verification_code_expired",
        "verification_code_used",
        "verification_attempts_exceeded",
        "verification_code_missing",
      ].includes(err.code)) {
        setOtp(Array(OTP_LENGTH).fill(""));
        otpRefs.current[0]?.focus();
      }
    } finally {
      setVerifying(false);
    }
  };

  const resendCode = async () => {
    if (!EMAIL_RE.test(registeredEmail)) {
      setOtpError(new Error("Enter the email address you registered with."));
      return;
    }
    setResending(true);
    setOtpError(null);
    setOtpMessage("");
    try {
      await api.resendOtp(registeredEmail);
      setOtp(Array(OTP_LENGTH).fill(""));
      setOtpMessage("If your account still needs verification, a new 6-digit code is on its way. Check your inbox and spam folder.");
      setCooldown(RESEND_SECONDS);
      otpRefs.current[0]?.focus();
    } catch (err) {
      if (err.code === "email_already_verified") {
        setSuccessMessage("This email address is already verified. You can sign in.");
        setStep("success");
      } else {
        setOtpError(err);
        if (err.retryAfter) setCooldown(err.retryAfter);
      }
    } finally {
      setResending(false);
    }
  };

  if (step === "success") {
    return (
      <AuthLayout lockScroll className="auth-page-register">
        <div className="auth-state">
          <div className="auth-status-icon auth-status-icon-ok"><CheckIcon size={34} /></div>
          <span className="auth-eyebrow">You are all set</span>
          <h1 className="auth-title">Email Verified Successfully!</h1>
          <p className="auth-subtitle">
            {successMessage || "Your email address is verified."} You can now sign in to
            V2I Teaser Studio and start creating launch teasers.
          </p>
          <p className="auth-email-chip"><MailIcon size={16} /> {registeredEmail}</p>
          <Link className="auth-btn" to="/login">Continue to Login</Link>
        </div>
      </AuthLayout>
    );
  }

  if (step === "otp") {
    return (
      <AuthLayout wide lockScroll className="auth-page-register">
        <div className="auth-state">
          <div className="auth-status-icon auth-status-icon-mail"><MailIcon size={32} /></div>
          <span className="auth-eyebrow">Check your inbox</span>
          <h1 className="auth-title">Verify your email address</h1>
          <p className="auth-subtitle">
            We sent a 6-digit verification code to{" "}
            <b className="auth-inline-strong">{registeredEmail}</b>. Enter it below to
            create and activate your account.
          </p>

          <form className="auth-form auth-otp-form" onSubmit={verifyCode} noValidate>
            <div className="otp-field">
              <label className="auth-label" htmlFor="otp-0">Verification code</label>
              <div className="otp-inputs" role="group" aria-label="6-digit verification code">
                {otp.map((digit, index) => (
                  <input
                    key={index}
                    id={`otp-${index}`}
                    ref={(element) => { otpRefs.current[index] = element; }}
                    className="otp-input"
                    type="text"
                    inputMode="numeric"
                    pattern="[0-9]*"
                    maxLength={1}
                    autoComplete={index === 0 ? "one-time-code" : "off"}
                    value={digit}
                    onChange={changeOtp(index)}
                    onKeyDown={keyOtp(index)}
                    onPaste={pasteOtp}
                    onFocus={(event) => event.target.select()}
                    aria-label={`Verification code digit ${index + 1}`}
                  />
                ))}
              </div>
              <p className="auth-hint">The code expires after 2 minutes and can be used only once.</p>
            </div>

            {otpError && (
              <div className="auth-alert auth-alert-error" role="alert">
                <AlertIcon size={20} />
                <div>{otpError.message}</div>
              </div>
            )}
            {otpMessage && <div className="auth-alert auth-alert-success" role="status">{otpMessage}</div>}

            <button className="auth-btn" type="submit" disabled={verifying || !otp.every(Boolean)}>
              {verifying ? <><span className="auth-spinner" /> Verifying…</> : <>Verify email <ArrowRightIcon size={17} /></>}
            </button>
            <button
              className="auth-btn auth-btn-secondary"
              type="button"
              onClick={resendCode}
              disabled={resending || cooldown > 0}
            >
              {resending
                ? <><span className="auth-spinner auth-spinner-dark" /> Sending…</>
                : cooldown > 0
                  ? `Resend code in ${formatCountdown(cooldown)}`
                  : "Resend verification code"}
            </button>
          </form>

          <p className="auth-switch">
            Wrong email or already verified? <Link to="/login">Back to sign in</Link>
          </p>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout wide lockScroll className="auth-page-register">
      <header className="auth-card-head">
        <span className="auth-eyebrow">Create account</span>
        <h1 className="auth-title">Start creating launch teasers</h1>
        <p className="auth-subtitle">
          Set up your studio account. We will email you a one-time code to verify
          your address. Your account is created after the code is verified.
        </p>
      </header>

      <form className="auth-form auth-form-register" onSubmit={submit} noValidate>
        <input
          ref={fileInput}
          id="register-photo"
          type="file"
          accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"
          onChange={choosePhoto}
          hidden
        />

        <div className="register-columns">
          <div className="auth-field">
            <label className="auth-label" htmlFor="register-name">Full name</label>
            <input
              id="register-name"
              className="auth-input"
              type="text"
              value={form.full_name}
              onChange={set("full_name")}
              autoComplete="name"
              placeholder="Jordan Lee"
              aria-invalid={errors.full_name ? "true" : undefined}
              aria-describedby={errors.full_name ? "register-name-error" : undefined}
            />
            {errors.full_name && <p className="field-err" id="register-name-error">{errors.full_name}</p>}
          </div>

          <div className="auth-field">
            <label className="auth-label" htmlFor="register-email">Email address</label>
            <input
              id="register-email"
              className="auth-input"
              type="email"
              value={form.email}
              onChange={set("email")}
              autoComplete="email"
              placeholder="you@company.com"
              aria-invalid={errors.email ? "true" : undefined}
              aria-describedby={errors.email ? "register-email-error" : undefined}
            />
            {errors.email && <p className="field-err" id="register-email-error">{errors.email}</p>}
          </div>
        </div>

        <div className="register-columns">
          <PasswordField
            id="register-password"
            value={form.password}
            onChange={set("password")}
            autoComplete="new-password"
            placeholder="Create a strong password"
            error={errors.password}
          />

          <PasswordField
            id="register-confirm"
            label="Confirm password"
            value={form.confirm}
            onChange={set("confirm")}
            autoComplete="new-password"
            placeholder="Re-enter your password"
            error={errors.confirm}
          />
        </div>

        <PasswordStrength password={form.password} />

        <div className="photo-field">
          <div className={`photo-preview ${preview ? "has-image" : ""}`.trim()}>
            {preview ? <img src={preview} alt="Profile photo preview" /> : <UserIcon size={16} />}
          </div>
          <div className="photo-copy">
            <span className="auth-label">Profile photo <em className="auth-optional">Optional</em></span>
            <div className="photo-actions">
              <button type="button" className="auth-upload-btn" onClick={() => fileInput.current?.click()}>
                <UploadIcon size={14} /> {photo ? "Change" : "Choose"}
              </button>
              {photo && (
                <button type="button" className="auth-remove-btn" onClick={removePhoto}>
                  Remove
                </button>
              )}
            </div>
          </div>
          {errors.photo && <p className="field-err">{errors.photo}</p>}
        </div>

        {error && (
          <div className="auth-alert auth-alert-error" role="alert">
            <AlertIcon size={20} />
            <div>{error.message}</div>
          </div>
        )}

        <button className="auth-btn" type="submit" disabled={busy}>
          {busy ? <><span className="auth-spinner" /> Sending code…</> : <>Create account <ArrowRightIcon size={17} /></>}
        </button>
        <p className="auth-terms">
          By creating an account you agree to keep your login details private and
          use the studio responsibly.
        </p>
      </form>

      <p className="auth-switch">
        Already have an account? <Link to="/login">Sign in</Link>
      </p>
    </AuthLayout>
  );
}
