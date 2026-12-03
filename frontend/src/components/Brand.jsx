import { useId } from "react";

export function LogoMark({ size = 44, className = "" }) {
  const id = useId().replace(/:/g, "");
  const gradient = `v2i-gradient-${id}`;
  return (
    <svg
      className={`brand-mark ${className}`.trim()}
      width={size}
      height={size}
      viewBox="0 0 52 48"
      role="img"
      aria-label="V2I Teaser Studio logo"
      style={{ width: size, height: size, flex: "none" }}
    >
      <defs>
        <linearGradient id={gradient} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0%" stopColor="#38BDF8" />
          <stop offset="52%" stopColor="#6366F1" />
          <stop offset="100%" stopColor="#A855F7" />
        </linearGradient>
      </defs>
      <path
        d="M9 7.2c0-2.6 2.8-4.2 5-2.9l27.5 15.6c2.2 1.3 2.2 4.5 0 5.8L14 41.3c-2.2 1.3-5-.3-5-2.9V7.2Z"
        fill={`url(#${gradient})`}
      />
      <path
        d="M17.5 16.4 29.6 24l-12.1 7.6V16.4Z"
        fill="#fff"
        opacity="0.94"
      />
    </svg>
  );
}

export default function Brand({ size = 46, dark = false, className = "" }) {
  return (
    <div
      className={`brand ${dark ? "brand-on-dark" : ""} ${className}`.trim()}
      style={{ "--brand-size": `${size}px` }}
    >
      <LogoMark size={size} />
      <div className="brand-text">
        <span className="brand-name">V2I</span>
        <span className="brand-sub">Teaser Studio</span>
      </div>
    </div>
  );
}
