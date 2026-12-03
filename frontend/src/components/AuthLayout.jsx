import { useEffect } from "react";
import { Link } from "react-router-dom";
import Brand from "./Brand.jsx";
import { ArrowLeftIcon, CheckIcon, ShieldIcon, SparkleIcon } from "./Icons.jsx";

const POINTS = [
  "Upload a product video and get a polished launch teaser.",
  "Keep projects, videos and jobs organised in one workspace.",
  "Export ready-to-post images in minutes, not hours.",
];

export default function AuthLayout({ children, wide = false, className = "", lockScroll = false }) {
  useEffect(() => {
    if (!lockScroll) return undefined;
    document.body.classList.add("no-scroll");
    return () => document.body.classList.remove("no-scroll");
  }, [lockScroll]);

  return (
    <div className={`auth-page ${className}`.trim()}>
      <aside className="auth-aside" aria-label="V2I Teaser Studio">
        <div className="auth-aside-glow auth-aside-glow-a" aria-hidden="true" />
        <div className="auth-aside-glow auth-aside-glow-b" aria-hidden="true" />

        <Link to="/" className="auth-brand-link" aria-label="V2I Teaser Studio home">
          <Brand dark size={46} />
        </Link>

        <div className="auth-aside-body">
          <p className="auth-kicker">
            <SparkleIcon size={16} />
            Create. Tease. Launch.
          </p>
          <h2 className="auth-aside-title">
            Turn your video into a stunning launch teaser.
          </h2>
          <p className="auth-aside-copy">
            A focused studio for product teams who want campaign-ready visuals
            without a design backlog.
          </p>
          <ul className="auth-points">
            {POINTS.map((point) => (
              <li key={point}>
                <span className="auth-point-icon"><CheckIcon size={14} /></span>
                {point}
              </li>
            ))}
          </ul>
        </div>

        <div className="auth-aside-foot">
          <ShieldIcon size={16} />
          Secure accounts, private projects, verified access.
        </div>
      </aside>

      <main className="auth-main">
        <div className="auth-mobile-brand">
          <Link to="/" aria-label="V2I Teaser Studio home">
            <Brand size={38} />
          </Link>
        </div>
        <div className={`auth-topbar ${wide ? "auth-topbar-wide" : ""}`.trim()}>
          <Link to="/" className="auth-home-link">
            <ArrowLeftIcon size={20} />
            Back
          </Link>
        </div>
        <div className={`auth-card ${wide ? "auth-card-wide" : ""}`.trim()}>
          {children}
        </div>
        <p className="auth-footnote">
          © {new Date().getFullYear()} V2I Teaser Studio · Secure authentication
        </p>
      </main>
    </div>
  );
}
