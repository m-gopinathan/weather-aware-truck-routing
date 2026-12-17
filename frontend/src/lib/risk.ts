export const RISK_COLORS = [
  "#2e9e5b",
  "#f2c230",
  "#f08a1c",
  "#d63a2f",
  "#7a0f12",
] as const;

export const UNKNOWN_RISK_COLOR = "#64748b";

export const RISK_NAMES = [
  "Low",
  "Moderate",
  "High",
  "Severe",
  "No Travel",
] as const;

export const RISK_KEYS = [
  "LOW",
  "MODERATE",
  "HIGH",
  "SEVERE",
  "NO_TRAVEL",
  "UNKNOWN",
] as const;

export type RiskLevel = -1 | 0 | 1 | 2 | 3 | 4;

export function getRiskMeta(level: number): {
  level: RiskLevel;
  color: string;
  name: string;
  textColor: string;
} {
  if (level < 0) {
    return {
      level: -1,
      color: UNKNOWN_RISK_COLOR,
      name: "Unknown",
      textColor: "#f8fafc",
    };
  }
  const clamped = Math.max(0, Math.min(4, Math.round(level))) as
    0 | 1 | 2 | 3 | 4;
  return {
    level: clamped,
    color: RISK_COLORS[clamped],
    name: RISK_NAMES[clamped],
    textColor: clamped === 1 ? "#0f172a" : "#ffffff",
  };
}
