import { PRESETS, inkOn, isHex } from "../util";

const Check = ({ color }) => (
  <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke={color} strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" /></svg>
);

// Colour picker styled like the palette box in the design reference: a white rounded panel of swatches.
export default function PaletteField({ id, label, value, onChange, error }) {
  const current = (value || "").toUpperCase();
  const isPreset = PRESETS.some((p) => p.hex === current);
  const custom = isHex(current) && !isPreset;
  return (
    <div className="palfield">
      <label htmlFor={id}>{label}</label>
      <div className="palette" role="radiogroup" aria-label={label}>
        <div className="palcap">Click a colour to use it</div>
        <div className="swatches">
          {PRESETS.map((p) => {
            const on = current === p.hex;
            return (
              <button key={p.hex} type="button" role="radio" aria-checked={on} aria-label={`${p.name} ${p.hex}`} title={`${p.name} ${p.hex}`}
                className={`sw ${on ? "on" : ""}`} style={{ background: p.hex }} onClick={() => onChange(p.hex)}>
                {on && <Check color={inkOn(p.hex)} />}
              </button>
            );
          })}
          <label className={`sw custom ${custom ? "on" : ""}`} title="Pick any colour" style={custom ? { background: current } : undefined}>
            {custom ? <Check color={inkOn(current)} /> : <span aria-hidden="true">+</span>}
            <span className="sr">Custom colour for {label}</span>
            <input type="color" className="sr" value={isHex(current) ? current.toLowerCase() : "#000000"} onChange={(e) => onChange(e.target.value.toUpperCase())} />
          </label>
        </div>
      </div>
      <input id={id} className="hexin" value={value} onChange={(e) => onChange(e.target.value)} placeholder="#RRGGBB" maxLength={7} aria-invalid={!!error} spellCheck="false" />
      {error && <div className="field-err">{error}</div>}
    </div>
  );
}
