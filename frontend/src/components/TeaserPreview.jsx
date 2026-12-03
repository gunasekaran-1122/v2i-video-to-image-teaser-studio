import { useLayoutEffect, useRef } from "react";
import { badgeDate, inkOn, isHex, mix, shade } from "../util";

// Text that starts at `max` px and shrinks until it fits its box (mirrors what the server does on the real image).
function FitText({ text, max, min = 9, className, style }) {
  const ref = useRef(null);
  useLayoutEffect(() => {
    const el = ref.current;
    let size = max;
    el.style.fontSize = size + "px";
    while (size > min && el.scrollWidth > el.clientWidth) { size -= 1; el.style.fontSize = size + "px"; }
  }, [text, max, min]);
  return <div ref={ref} className={className} style={style}>{text}</div>;
}

// Approximation of the server-rendered 1080x1350 teaser. The real PNG is produced by the backend.
export default function TeaserPreview({ primary, secondary, date, email, mobile, heading, subheading }) {
  const h = heading?.trim() || "Something New";
  const sub = subheading?.trim() || "Is Coming";
  const p = isHex(primary) ? primary : "#403734";
  const sec = isHex(secondary) ? secondary : "#FE8A01";
  const glow = mix(sec, 0.25);
  const text = inkOn(p);
  return (
    <div className="tz" style={{ background: `radial-gradient(circle at 50% 52%, ${glow}, ${p} 68%)`, color: text }} aria-label="Teaser preview">
      <div className="c1" style={{ borderColor: glow }} /><div className="c2" style={{ borderColor: glow }} />
      <FitText className="t1" text={h} max={30} />
      <FitText className="t2" text={sub} max={24} style={{ color: glow }} />
      <div className="prod" />
      <div className="bdg"><i style={{ background: shade(p, 0.42), color: glow }}>LAUNCH DATE</i><u style={{ background: glow, color: inkOn(glow) }}>{badgeDate(date)}</u></div>
      <div className="ct">{email || "you@example.com"} &nbsp;|&nbsp; {mobile || "+91 XXXXX XXXXX"}</div>
    </div>
  );
}