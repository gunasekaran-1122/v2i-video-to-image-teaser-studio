import { useId, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import "../styles.css";
import Brand from "../components/Brand.jsx";
import { useAuth } from "../auth.jsx";

/* ---------------------------------------------------------------- themes */
const THEMES = {
  orange: {
    grad0: "#FFC14D",
    grad1: "#FE8A01",
    accent: "#FFFFFF",
    badgeText: "#FFF1CC",
    subtitle: "#FFF1CC",
  },
  brown: {
    grad0: "#7A6660",
    grad1: "#403734",
    accent: "#FE8A01",
    badgeText: "#FFD39A",
    subtitle: "#FFD39A",
  },
  red: {
    grad0: "#E5584F",
    grad1: "#8E1812",
    accent: "#FFD39A",
    badgeText: "#FFD6D2",
    subtitle: "#FFD6D2",
  },
  navy: {
    grad0: "#2F5F9E",
    grad1: "#0E2240",
    accent: "#FE8A01",
    badgeText: "#BFE3FF",
    subtitle: "#BFE3FF",
  },
};

/* -------------------------------------------------------------- products */
function Speaker({ bid, did, accent }) {
  return (
    <g transform="translate(540 700) scale(1.35)">
      <ellipse cx="0" cy="232" rx="190" ry="24" fill="#000" opacity="0.3" />
      <rect x="-150" y="-215" width="300" height="440" rx="96" fill={`url(#${bid})`} />
      <rect x="-118" y="-150" width="236" height="250" rx="64" fill={`url(#${did})`} />
      <rect x="-150" y="120" width="300" height="16" fill={accent} />
      <circle cx="0" cy="-180" r="14" fill={accent} />
      <rect x="-34" y="170" width="68" height="10" rx="5" fill="#6d6d78" />
      <path
        d="M-138 -120Q-146 0-136 100"
        stroke="#fff"
        strokeOpacity="0.2"
        strokeWidth="8"
        fill="none"
        strokeLinecap="round"
      />
    </g>
  );
}

function Watch() {
  return (
    <g transform="translate(540 700) scale(0.85)">
      <ellipse cx="0" cy="345" rx="150" ry="20" fill="#000" opacity="0.3" />
      <rect x="-62" y="-330" width="124" height="660" rx="30" fill="#111" />
      <g fill="#000" opacity="0.25">
        <circle cy="205" r="7" />
        <circle cy="240" r="7" />
        <circle cy="275" r="7" />
      </g>
      <rect x="125" y="-40" width="16" height="56" rx="6" fill="#6d6d78" />
      <rect
        x="-125"
        y="-150"
        width="250"
        height="300"
        rx="62"
        fill="#2a2a30"
        stroke="#6d6d78"
        strokeWidth="6"
      />
      <rect x="-105" y="-130" width="210" height="260" rx="48" fill="#08080a" />
      <text y="-52" textAnchor="middle" fontSize="24" fill="#9a9aa6">
        SAT 5
      </text>
      <text y="28" textAnchor="middle" fontSize="78" fontWeight="800" fill="#fff">
        10:09
      </text>
      <rect x="-70" y="62" width="140" height="10" rx="5" fill="#FE8A01" />
    </g>
  );
}

/* ------------------------------------------------------------ teaser poster */
const POSTER_WIDTH = 1080;
const BADGE_WIDTH = 360;
const BADGE_X = (POSTER_WIDTH - BADGE_WIDTH) / 2;

function Poster({ variant, product = "speaker", headline, subhead, date }) {
  const uid = useId().replace(/:/g, "");
  const t = THEMES[variant] || THEMES.orange;
  const gid = `pg-${uid}`;
  const bid = `pb-${uid}`;
  const did = `pd-${uid}`;
  const isWatch = product === "watch";
  const title = headline ?? (isWatch ? "Meet Pulse" : "Hear It Loud");
  const sub = subhead ?? (isWatch ? "Launching Soon" : "Drops Soon");
  const badgeDate =
    date ??
    (isWatch
      ? variant === "navy"
        ? "22 JAN 2027"
        : "12 FEB 2027"
      : "15 JAN 2027");

  return (
    <svg
      viewBox="0 0 1080 1280"
      preserveAspectRatio="xMidYMid slice"
      role="img"
      aria-label={`${title} launch teaser`}
    >
      <defs>
        <radialGradient id={gid} cx="0.5" cy="0.55" r="0.75">
          <stop offset="0" stopColor={t.grad0} />
          <stop offset="0.7" stopColor={t.grad1} />
        </radialGradient>
        <linearGradient id={bid} x1="0" x2="1">
          <stop offset="0" stopColor="#3b3b44" />
          <stop offset="0.45" stopColor="#1d1d21" />
          <stop offset="1" stopColor="#0c0c0e" />
        </linearGradient>
        <pattern id={did} width="18" height="18" patternUnits="userSpaceOnUse">
          <circle cx="9" cy="9" r="3.2" fill="#5a5a66" />
        </pattern>
      </defs>

      <rect width="1080" height="1280" fill={`url(#${gid})`} />

      <g fill="none" stroke="#fff" strokeOpacity="0.22" strokeWidth="3">
        <circle cx="540" cy="700" r="340" />
        <circle cx="160" cy="850" r="110" />
        <circle cx="940" cy="470" r="150" />
        <circle cx="900" cy="860" r="22" />
        <circle cx="110" cy="480" r="16" />
      </g>

      <g fill="#fff" fillOpacity="0.3">
        <path d="M200 560l24 40h-48z" />
        <path d="M880 640l22 38h-44z" />
        <path d="M260 960l18 30h-36z" />
      </g>

      <text x="540" y="160" textAnchor="middle" fontSize="108" fontWeight="900" fill="#fff">
        {title}
      </text>

      <g stroke="#fff" strokeOpacity="0.6" strokeWidth="3">
        <path d="M120 232h200" />
        <path d="M760 232h200" />
      </g>

      <text
        x="540"
        y="250"
        textAnchor="middle"
        fontSize="68"
        fontWeight="800"
        fontStyle="italic"
        fill={t.subtitle}
      >
        {sub}
      </text>

      {isWatch ? <Watch /> : <Speaker bid={bid} did={did} accent={t.accent} />}

      <g transform={`translate(${BADGE_X} 1030)`}>
        <rect width={BADGE_WIDTH} height="44" rx="10" fill="#000" fillOpacity="0.45" />
        <text x={BADGE_WIDTH / 2} y="30" textAnchor="middle" fontSize="22" letterSpacing="4" fill={t.badgeText}>
          LAUNCH DATE
        </text>
        <rect y="44" width={BADGE_WIDTH} height="92" rx="14" fill={t.badgeText} />
        <text x={BADGE_WIDTH / 2} y="108" textAnchor="middle" fontSize="50" fontWeight="800" fill="#1a1a1a">
          {badgeDate}
        </text>
      </g>

      <text x="540" y="1240" textAnchor="middle" fontSize="28" fill="#fff" fillOpacity="0.9">
        hello@yourbrand.com   |   +91 98765 43210
      </text>
    </svg>
  );
}

/* --------------------------------------------------------- how-it-works art */
function FrameShot() {
  const uid = useId().replace(/:/g, "");
  const sg = `fs-${uid}`;
  const bid = `fb-${uid}`;
  const did = `fd-${uid}`;
  return (
    <svg
      viewBox="0 0 800 1000"
      preserveAspectRatio="xMidYMid slice"
      role="img"
      aria-label="A frame from a product video of a portable speaker on a table"
    >
      <defs>
        <linearGradient id={sg} x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#d8d0ca" />
          <stop offset="1" stopColor="#a89d96" />
        </linearGradient>
        <linearGradient id={bid} x1="0" x2="1">
          <stop offset="0" stopColor="#3b3b44" />
          <stop offset="0.45" stopColor="#1d1d21" />
          <stop offset="1" stopColor="#0c0c0e" />
        </linearGradient>
        <pattern id={did} width="18" height="18" patternUnits="userSpaceOnUse">
          <circle cx="9" cy="9" r="3.2" fill="#5a5a66" />
        </pattern>
      </defs>

      <rect width="800" height="1000" fill={`url(#${sg})`} />
      <rect y="720" width="800" height="280" fill="#7d716b" opacity="0.55" />

      <g transform="translate(400 500)">
        <ellipse cx="0" cy="232" rx="190" ry="24" fill="#000" opacity="0.3" />
        <rect x="-150" y="-215" width="300" height="440" rx="96" fill={`url(#${bid})`} />
        <rect x="-118" y="-150" width="236" height="250" rx="64" fill={`url(#${did})`} />
        <rect x="-150" y="120" width="300" height="16" fill="#FE8A01" />
        <circle cx="0" cy="-180" r="14" fill="#FE8A01" />
        <rect x="-34" y="170" width="68" height="10" rx="5" fill="#6d6d78" />
        <path
          d="M-138 -120Q-146 0-136 100"
          stroke="#fff"
          strokeOpacity="0.2"
          strokeWidth="8"
          fill="none"
          strokeLinecap="round"
        />
      </g>

      <g fill="none" stroke="#fff" strokeWidth="4" opacity="0.85">
        <path d="M40 90V40h50" />
        <path d="M710 40h50v50" />
        <path d="M40 910v50h50" />
        <path d="M760 910v50h-50" />
      </g>
      <circle cx="86" cy="86" r="9" fill="#E5302A" />
      <text x="106" y="95" fontSize="24" fontWeight="700" fill="#fff">
        REC 00:04
      </text>
      <rect x="60" y="900" width="680" height="8" rx="4" fill="#fff" opacity="0.4" />
      <rect x="60" y="900" width="250" height="8" rx="4" fill="#fff" />
      <circle cx="310" cy="904" r="12" fill="#FE8A01" />
    </svg>
  );
}

function CutShot() {
  const uid = useId().replace(/:/g, "");
  const bid = `cb-${uid}`;
  const did = `cd-${uid}`;
  return (
    <svg
      viewBox="0 0 800 1000"
      preserveAspectRatio="xMidYMid meet"
      role="img"
      aria-label="The speaker cut out from its background"
    >
      <defs>
        <linearGradient id={bid} x1="0" x2="1">
          <stop offset="0" stopColor="#3b3b44" />
          <stop offset="0.45" stopColor="#1d1d21" />
          <stop offset="1" stopColor="#0c0c0e" />
        </linearGradient>
        <pattern id={did} width="18" height="18" patternUnits="userSpaceOnUse">
          <circle cx="9" cy="9" r="3.2" fill="#5a5a66" />
        </pattern>
      </defs>
      <g transform="translate(400 500) scale(1.15)">
        <ellipse cx="0" cy="232" rx="190" ry="24" fill="#000" opacity="0.3" />
        <rect x="-150" y="-215" width="300" height="440" rx="96" fill={`url(#${bid})`} />
        <rect x="-118" y="-150" width="236" height="250" rx="64" fill={`url(#${did})`} />
        <rect x="-150" y="120" width="300" height="16" fill="#FE8A01" />
        <circle cx="0" cy="-180" r="14" fill="#FE8A01" />
        <rect x="-34" y="170" width="68" height="10" rx="5" fill="#6d6d78" />
        <path
          d="M-138 -120Q-146 0-136 100"
          stroke="#fff"
          strokeOpacity="0.2"
          strokeWidth="8"
          fill="none"
          strokeLinecap="round"
        />
      </g>
    </svg>
  );
}

function MiniDetails() {
  return (
    <div className="landing-mini">
      <div>
        <span>Colours</span>
        <i>
          <u style={{ background: "#FE8A01" }} />
          <u style={{ background: "#403734" }} />
        </i>
      </div>
      <div>
        <span>Launch date</span>15 Jan 2027
      </div>
      <div>
        <span>Heading</span>Hear It Loud
      </div>
      <div>
        <span>Subheading</span>Drops Soon
      </div>
      <div>
        <span>Contact</span>Email, mobile
      </div>
    </div>
  );
}

const STEPS = [
  {
    title: "Upload your video",
    desc: "Add it to a project. V2I extracts frames and scores each one.",
    shot: <FrameShot />,
  },
  {
    title: "Product is isolated",
    desc: "The product is separated from the background automatically.",
    shot: <CutShot />,
    cut: true,
  },
  {
    title: "Add your details",
    desc: "Pick colours, a date, a heading and how people can reach you.",
    shot: <MiniDetails />,
  },
  {
    title: "Download the teaser",
    desc: "Get a 1080 × 1350 image, sized for social feeds.",
    shot: <Poster variant="brown" />,
  },
];

const SWATCHES = [
  { key: "orange", hex: "#FE8A01", label: "Orange" },
  { key: "brown", hex: "#5B4A44", label: "Brown" },
  { key: "red", hex: "#B5231C", label: "Red" },
];

/* ------------------------------------------------------------- landing page */
export default function LandingPage() {
  const [colour, setColour] = useState("orange");
  const { startDemo } = useAuth();
  const navigate = useNavigate();

  const scrollTo = (id) => {
    const el = document.getElementById(id);
    if (el) el.scrollIntoView({ behavior: "smooth" });
  };

  const openDemo = () => {
    startDemo();
    navigate("/", { replace: true });
    window.scrollTo({ top: 0 });
  };

  return (
    <div className="landing-page">
      {/* ---- Nav ---- */}
      <header className="landing-header">
        <nav className="landing-nav" aria-label="Main">
          <Link to="/" className="landing-logo" aria-label="V2I Teaser Studio home">
            <Brand size={38} />
          </Link>
          <ul className="landing-nav-links">
            <li>
              <button type="button" className="landing-nav-link" onClick={() => scrollTo("how")}>
                How it works
              </button>
            </li>
            <li>
              <button type="button" className="landing-nav-link" onClick={() => scrollTo("control")}>
                What you control
              </button>
            </li>
            <li>
              <Link className="landing-nav-link landing-nav-link-ghost" to="/login">
                Sign in
              </Link>
            </li>
            <li>
              <button type="button" className="landing-nav-link landing-nav-link-demo" onClick={openDemo}>
                Try demo
              </button>
            </li>
            <li>
              <Link className="landing-nav-link landing-nav-link-auth" to="/register">
                Create account
              </Link>
            </li>
          </ul>
        </nav>
      </header>

      <main id="top">
        {/* ---- Hero ---- */}
        <section className="landing-hero">
          <div>
            <h1 className="landing-hero-title">
              Turn a product video into a launch teaser.
            </h1>
            <p className="landing-hero-desc">
              Upload a short clip of your product. V2I picks the frames, cuts the
              product out, and designs a ready-to-post teaser in your colours, with
              your launch date and contact details.
            </p>
            <div className="landing-hero-ctas">
              <button type="button" className="landing-btn landing-btn-demo" onClick={openDemo}>
                Try demo
              </button>
              <Link to="/register" className="landing-btn">
                Make your first teaser
              </Link>
              <button
                type="button"
                className="landing-btn landing-btn-ghost"
                onClick={() => scrollTo("how")}
              >
                See how it works
              </button>
            </div>
            <p className="landing-demo-note">No sign-up needed for the demo.</p>
          </div>

          <div className="landing-hero-preview">
            <div className="landing-poster">
              {["orange", "brown", "red"].map((variant) => (
                <div
                  key={variant}
                  className={`landing-poster-layer${colour === variant ? " is-on" : ""}`}
                >
                  <Poster variant={variant} />
                </div>
              ))}
            </div>
            <div className="landing-pick" role="group" aria-label="Teaser colour">
              <span>Same video, new colours</span>
              {SWATCHES.map((swatch) => (
                <button
                  key={swatch.key}
                  type="button"
                  className={`landing-swatch${colour === swatch.key ? " is-active" : ""}`}
                  style={{ background: swatch.hex }}
                  aria-label={swatch.label}
                  aria-pressed={colour === swatch.key}
                  onClick={() => setColour(swatch.key)}
                />
              ))}
            </div>
          </div>
        </section>

        {/* ---- How it works ---- */}
        <section id="how" className="landing-section landing-section-how">
          <div className="landing-container">
            <h2 className="landing-heading">
              From raw clip to finished teaser in four steps
            </h2>
            <p className="landing-sub">
              Processing runs in the background, so you can leave the page and come
              back. Progress shows on every video.
            </p>

            <ol className="landing-steps">
              {STEPS.map((step, index) => (
                <li className="landing-step" key={step.title}>
                  <div className={`landing-step-shot${step.cut ? " is-cut" : ""}`}>
                    {step.shot}
                  </div>
                  <h3 className="landing-step-title">
                    <span className="landing-step-num">{index + 1}</span>
                    {step.title}
                  </h3>
                  <p className="landing-step-desc">{step.desc}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* ---- What you control ---- */}
        <section id="control" className="landing-section landing-section-dark">
          <div className="landing-container landing-control-split">
            <div>
              <h2 className="landing-heading landing-heading-light">
                Every teaser looks like your launch
              </h2>
              <p className="landing-sub landing-sub-light">
                Change the look without touching a design tool.
              </p>
              <dl className="landing-dl">
                <dt>Colours</dt>
                <dd>Eleven presets, or any custom colour by hex code.</dd>
                <dt>Launch date</dt>
                <dd>Shown as a badge, so people know when to come back.</dd>
                <dt>Heading and subheading</dt>
                <dd>Your words, sized to fit automatically.</dd>
                <dt>Email and mobile number</dt>
                <dd>Printed along the bottom so buyers can reach you.</dd>
              </dl>
              <p className="landing-spec">
                Projects keep your videos organised, and every generation is saved
                so you can download it again later.
              </p>
            </div>

            <div className="landing-gallery" aria-label="Teasers made with V2I">
              <div className="landing-gallery-item">
                <Poster variant="navy" product="watch" />
              </div>
              <div className="landing-gallery-item">
                <Poster variant="orange" product="watch" />
              </div>
              <div className="landing-gallery-item">
                <Poster variant="orange" />
              </div>
              <div className="landing-gallery-item">
                <Poster variant="brown" />
              </div>
              <div className="landing-gallery-item">
                <Poster variant="red" />
              </div>
            </div>
          </div>
        </section>

        {/* ---- Final CTA ---- */}
        <section className="landing-final">
          <div className="landing-container">
            <h2 className="landing-heading landing-heading-center">
              Your next launch is one video away
            </h2>
            <p className="landing-sub landing-sub-center">
              Create an account, upload a clip, and have a teaser to post today.
            </p>
            <div className="landing-final-ctas">
              <button type="button" className="landing-btn landing-btn-demo" onClick={openDemo}>
                Try demo
              </button>
              <Link to="/register" className="landing-btn">
                Create your account
              </Link>
              <Link to="/login" className="landing-btn landing-btn-ghost">
                Sign in
              </Link>
            </div>
          </div>
        </section>
      </main>

      {/* ---- Footer ---- */}
      <footer className="landing-footer">
        <div className="landing-container landing-footer-inner">
          <span>V2I Teaser Studio</span>
          <span>Product video to launch teaser</span>
        </div>
      </footer>
    </div>
  );
}
