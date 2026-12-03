import { useState } from "react";
import { BRAND } from "../util";

// Decorative brand palette strip: click a swatch to copy its hex code (as in the design reference).
export default function CopyPalette() {
  const [msg, setMsg] = useState("Click color to copy to clipboard");
  const copy = async (hex) => {
    try { await navigator.clipboard.writeText(hex); setMsg(`Copied ${hex}`); }
    catch { setMsg(`${hex} (copy not available here)`); }
    setTimeout(() => setMsg("Click color to copy to clipboard"), 1800);
  };
  const items = [["Light grey", BRAND.bg], ["Brown", BRAND.brown], ["Orange", BRAND.orange], ["Charcoal", BRAND.charcoal], ["Black", BRAND.black]];
  return (
    <div className="copypal">
      <div className="palcap" aria-live="polite">{msg}</div>
      <div className="palette inline">
        {items.map(([n, h]) => <button key={h} type="button" className="sw" style={{ background: h }} aria-label={`Copy ${n} ${h}`} title={h} onClick={() => copy(h)} />)}
      </div>
    </div>
  );
}
