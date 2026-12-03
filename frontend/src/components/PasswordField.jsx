import { useMemo, useState } from "react";
import { CheckIcon, EyeIcon, EyeOffIcon } from "./Icons.jsx";

export const PASSWORD_RULES = [
  { key: "length", label: "At least 12 characters", test: (value) => value.length >= 12 },
  { key: "lower", label: "One lowercase letter", test: (value) => /[a-z]/.test(value) },
  { key: "upper", label: "One uppercase letter", test: (value) => /[A-Z]/.test(value) },
  { key: "number", label: "One number", test: (value) => /\d/.test(value) },
  { key: "special", label: "One special character", test: (value) => /[^A-Za-z0-9]/.test(value) },
];

export function passwordChecks(value = "") {
  return PASSWORD_RULES.map((rule) => ({ ...rule, ok: rule.test(value) }));
}

export function isStrongPassword(value = "") {
  return PASSWORD_RULES.every((rule) => rule.test(value));
}

export function PasswordStrength({ password = "" }) {
  const checks = useMemo(() => passwordChecks(password), [password]);
  const passed = checks.filter((check) => check.ok).length;
  const level = passed <= 2 ? "weak" : passed <= 4 ? "medium" : "strong";
  return (
    <div className="pw-strength" aria-live="polite">
      <div className={`pw-meter pw-meter-${level}`}>
        <i style={{ width: `${(passed / checks.length) * 100}%` }} />
      </div>
      <ul className="pw-rules">
        {checks.map((check) => (
          <li key={check.key} className={check.ok ? "ok" : ""}>
            <span className="pw-rule-icon">
              {check.ok ? <CheckIcon size={13} /> : <span className="pw-rule-dot" />}
            </span>
            {check.label}
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function PasswordField({
  id,
  label = "Password",
  value,
  onChange,
  autoComplete = "current-password",
  placeholder = "Enter your password",
  error,
  strength = false,
  hint,
}) {
  const [visible, setVisible] = useState(false);
  return (
    <div className="auth-field">
      <label className="auth-label" htmlFor={id}>{label}</label>
      <div className={`auth-input-wrap ${error ? "auth-input-wrap-error" : ""}`.trim()}>
        <input
          id={id}
          className="auth-input auth-input-password"
          type={visible ? "text" : "password"}
          value={value}
          onChange={onChange}
          autoComplete={autoComplete}
          placeholder={placeholder}
          aria-invalid={error ? "true" : undefined}
          aria-describedby={error ? `${id}-error` : hint ? `${id}-hint` : undefined}
          required
        />
        <button
          type="button"
          className="auth-eye"
          onClick={() => setVisible((current) => !current)}
          aria-label={visible ? "Hide password" : "Show password"}
          aria-pressed={visible}
        >
          {visible ? <EyeOffIcon /> : <EyeIcon />}
        </button>
      </div>
      {hint && !error && <p className="auth-hint" id={`${id}-hint`}>{hint}</p>}
      {error && <p className="field-err" id={`${id}-error`}>{error}</p>}
      {strength && <PasswordStrength password={value} />}
    </div>
  );
}
