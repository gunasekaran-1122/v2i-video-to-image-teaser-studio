import { useState } from "react";
import { api } from "../api";
import { validateTeaser, shade, isHex } from "../util";
import PaletteField from "./PaletteField.jsx";
import ShapeArt from "./ShapeArt.jsx";
import { ErrorBox } from "./ui.jsx";
import TeaserPreview from "./TeaserPreview.jsx";

const inDays = (n) => {
  const date = new Date();
  date.setDate(date.getDate() + n);
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
};

export default function TeaserForm({ videoId, prefill, onCreated }) {
  const [f, setF] = useState({
    primary_color: prefill?.primary_color || "#403734",
    secondary_color: prefill?.secondary_color || "#FE8A01",
    launch_date: prefill?.launch_date || inDays(30),
    contact_email: prefill?.contact_email || "",
    mobile_number: prefill?.mobile_number || "",
    heading: prefill?.metadata_json?.heading || "",
    subheading: prefill?.metadata_json?.subheading || "",
  });
  const [errors, setErrors] = useState({});
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);
  const setVal = (k, v) => { setF((s) => ({ ...s, [k]: v })); setErrors((x) => ({ ...x, [k]: undefined })); };
  const set = (k) => (e) => setVal(k, e.target.value);

  const submit = async (e) => {
    e.preventDefault();
    const v = validateTeaser(f);
    setErrors(v);
    if (Object.keys(v).length) return;
    setBusy(true); setError(null);
    const body = { ...f, primary_color: f.primary_color.toUpperCase(), secondary_color: f.secondary_color.toUpperCase() };
    // blank text means "use the default wording", so only send what the user typed
    for (const k of ["heading", "subheading"]) { body[k] = body[k].trim(); if (!body[k]) delete body[k]; }
    try { onCreated(await api.createGeneration(videoId, body)); }
    catch (err) { setError(err); setBusy(false); }
  };

  const field = (k, label, props = {}) => (
    <div>
      <label htmlFor={k}>{label}</label>
      <input id={k} value={f[k]} onChange={set(k)} aria-invalid={!!errors[k]} {...props} />
      {errors[k] && <div className="field-err">{errors[k]}</div>}
    </div>
  );

  return (
    <form className="row wrap" onSubmit={submit} noValidate>
      <div className="card grow">
        <div className="row wrap palhead">
          <div className="palart"><ShapeArt dark={shade(f.primary_color, 0.45)} mid={isHex(f.primary_color) ? f.primary_color : "#403734"} accent={isHex(f.secondary_color) ? f.secondary_color : "#FE8A01"} label="Your palette" /></div>
          <div className="grow"><h2 style={{ margin: 0 }}>Your colours</h2><div className="mut">Primary is the background. Secondary becomes the glow, badge and highlights.</div></div>
        </div>
        <PaletteField id="primary_color" label="Primary colour" value={f.primary_color} onChange={(v) => setVal("primary_color", v)} error={errors.primary_color} />
        <PaletteField id="secondary_color" label="Secondary colour" value={f.secondary_color} onChange={(v) => setVal("secondary_color", v)} error={errors.secondary_color} />
        <div className="row wrap">
          <div className="grow">{field("heading", "Main heading", { placeholder: "Something New", maxLength: 28 })}</div>
          <div className="grow">{field("subheading", "Highlighted heading", { placeholder: "Is Coming", maxLength: 24 })}</div>
        </div>
        <p className="mut small">Leave blank to keep "Something New Is Coming". Up to 28 and 24 characters.</p>
        {field("launch_date", "Launch date", { type: "date" })}
        {field("contact_email", "Contact email", { type: "email", placeholder: "you@example.com" })}
        {field("mobile_number", "Mobile number", { placeholder: "+91 98765 43210" })}
        <p className="mut small">10-digit Indian mobile starting 6 to 9. +91 is optional.</p>
        <ErrorBox error={error} />
        <button className="btn" disabled={busy}>{busy ? "Starting…" : "Generate teaser"}</button>
      </div>
      <div>
        <h2>Live preview</h2>
        <TeaserPreview heading={f.heading} subheading={f.subheading} primary={f.primary_color} secondary={f.secondary_color} date={f.launch_date} email={f.contact_email} mobile={f.mobile_number} />
        <p className="mut small" style={{ maxWidth: 324 }}>Layout is fixed. The final image is a 1080 x 1350 PNG.</p>
      </div>
    </form>
  );
}
