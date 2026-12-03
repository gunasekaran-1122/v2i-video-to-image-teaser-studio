// Geometric half/quarter-circle artwork (same construction as the design reference), recolourable.
export default function ShapeArt({ dark = "#111111", mid = "#38322F", accent = "#FE8A01", size = "100%", label = "Decorative pattern" }) {
  return (
    <svg viewBox="0 0 6 6" width={size} height={size} role="img" aria-label={label} style={{ display: "block" }}>
      {/* black half discs */}
      <path fill={dark} d="M0 0H2A1 1 0 0 1 0 0Z M2 0H4A1 1 0 0 1 2 0Z M0 1H2A1 1 0 0 1 0 1Z M2 1H4A1 1 0 0 1 2 1Z" />
      {/* top-right rounded block */}
      <path fill={mid} d="M4 2V1A1 1 0 0 1 5 0A1 1 0 0 1 6 1A1 1 0 0 1 5 2Z" />
      {/* middle row quarter discs */}
      <path fill={mid} d="M0 4A2 2 0 0 1 2 2V4Z M4 4A2 2 0 0 1 6 2V4Z" />
      <path fill={accent} d="M3 2A1 1 0 0 0 3 4Z M4 2A1 1 0 0 0 4 4Z" />
      {/* bottom row */}
      <path fill={accent} d="M0 4A1 1 0 0 1 0 6Z M1 4A1 1 0 0 1 1 6Z M2 4H4A2 2 0 0 1 2 6Z M4 6V5A1 1 0 0 1 5 4A1 1 0 0 1 6 5V6Z" />
    </svg>
  );
}
