export const RISK_COLORS = [
  "#2e7d32",
  "#f9a825",
  "#ef6c00",
  "#c62828",
  "#212121",
] as const;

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
] as const;

export type RiskLevel = 0 | 1 | 2 | 3 | 4;

export function getRiskMeta(level: number): {
  level: RiskLevel;
  color: string;
  name: string;
  textColor: string;
} {
  const clamped = Math.max(0, Math.min(4, Math.round(level))) as RiskLevel;
  return {
    level: clamped,
    color: RISK_COLORS[clamped],
    name: RISK_NAMES[clamped],
    textColor: clamped === 1 ? "#1f2937" : "#ffffff",
  };
}
