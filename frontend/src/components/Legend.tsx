import { RISK_COLORS, RISK_NAMES } from "../lib/risk";

export function Legend() {
  return (
    <div className="legend-box" aria-label="Weather risk legend">
      <div className="legend-title">Risk &amp; Corridor Heatmap</div>
      <div className="legend-items">
        {RISK_NAMES.map((name, idx) => (
          <div key={name} className="legend-item">
            <span
              className="legend-swatch"
              style={{ backgroundColor: RISK_COLORS[idx] }}
            />
            <span>{name}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
