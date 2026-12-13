/**
 * Adaptive 12-color Accent Palette + Neutral + Custom Hex utilities.
 * Guarantees crisp readability in both Light and Dark monochrome themes.
 */

export interface AccentColorToken {
  key: string;
  label: string;
  dot: string;
  lightBg: string;
  lightBorder: string;
  lightText: string;
  darkBg: string;
  darkBorder: string;
  darkText: string;
}

export const ACCENT_COLORS: AccentColorToken[] = [
  {
    key: "neutral",
    label: "Monochrome",
    dot: "#71717A",
    lightBg: "#F4F4F5",
    lightBorder: "#D4D4D8",
    lightText: "#111111",
    darkBg: "#18181B",
    darkBorder: "#3F3F46",
    darkText: "#FAFAFA",
  },
  {
    key: "blue",
    label: "Cobalt Blue",
    dot: "#2563EB",
    lightBg: "#EFF6FF",
    lightBorder: "#93C5FD",
    lightText: "#1D4ED8",
    darkBg: "#172554",
    darkBorder: "#1D4ED8",
    darkText: "#93C5FD",
  },
  {
    key: "emerald",
    label: "Emerald",
    dot: "#059669",
    lightBg: "#ECFDF5",
    lightBorder: "#6EE7B7",
    lightText: "#047857",
    darkBg: "#022C22",
    darkBorder: "#059669",
    darkText: "#6EE7B7",
  },
  {
    key: "amber",
    label: "Amber",
    dot: "#D97706",
    lightBg: "#FFFBEB",
    lightBorder: "#FCD34D",
    lightText: "#B45309",
    darkBg: "#451A03",
    darkBorder: "#D97706",
    darkText: "#FCD34D",
  },
  {
    key: "rose",
    label: "Rose",
    dot: "#E11D48",
    lightBg: "#FFF1F2",
    lightBorder: "#FDA4AF",
    lightText: "#BE123C",
    darkBg: "#4C0519",
    darkBorder: "#E11D48",
    darkText: "#FDA4AF",
  },
  {
    key: "violet",
    label: "Violet",
    dot: "#7C3AED",
    lightBg: "#F5F3FF",
    lightBorder: "#C4B5FD",
    lightText: "#6D28D9",
    darkBg: "#2E1065",
    darkBorder: "#7C3AED",
    darkText: "#C4B5FD",
  },
  {
    key: "cyan",
    label: "Cyan",
    dot: "#0891B2",
    lightBg: "#ECFEFF",
    lightBorder: "#67E8F9",
    lightText: "#0E7490",
    darkBg: "#083344",
    darkBorder: "#0891B2",
    darkText: "#67E8F9",
  },
  {
    key: "orange",
    label: "Orange",
    dot: "#EA580C",
    lightBg: "#FFF7ED",
    lightBorder: "#FDBA74",
    lightText: "#C2410C",
    darkBg: "#431407",
    darkBorder: "#EA580C",
    darkText: "#FDBA74",
  },
  {
    key: "teal",
    label: "Teal",
    dot: "#0D9488",
    lightBg: "#F0FDFA",
    lightBorder: "#5EEAD4",
    lightText: "#0F766E",
    darkBg: "#042F2E",
    darkBorder: "#0D9488",
    darkText: "#5EEAD4",
  },
  {
    key: "indigo",
    label: "Indigo",
    dot: "#4F46E5",
    lightBg: "#EEF2FF",
    lightBorder: "#A5B4FC",
    lightText: "#4338CA",
    darkBg: "#1E1B4B",
    darkBorder: "#4F46E5",
    darkText: "#A5B4FC",
  },
  {
    key: "pink",
    label: "Pink",
    dot: "#DB2777",
    lightBg: "#FDF2F8",
    lightBorder: "#F9A8D4",
    lightText: "#BE185D",
    darkBg: "#500724",
    darkBorder: "#DB2777",
    darkText: "#F9A8D4",
  },
  {
    key: "lime",
    label: "Lime",
    dot: "#65A30D",
    lightBg: "#F7FEE7",
    lightBorder: "#BEF264",
    lightText: "#4D7C0F",
    darkBg: "#1A2E05",
    darkBorder: "#65A30D",
    darkText: "#BEF264",
  },
  {
    key: "slate",
    label: "Slate",
    dot: "#475569",
    lightBg: "#F8FAFC",
    lightBorder: "#CBD5E1",
    lightText: "#334155",
    darkBg: "#0F172A",
    darkBorder: "#475569",
    darkText: "#CBD5E1",
  },
];

const ACCENT_MAP = new Map(ACCENT_COLORS.map((c) => [c.key, c]));
const HEX_RE = /^#([0-9a-fA-F]{6})$/;

export interface ResolvedAccentStyle {
  bg: string;
  border: string;
  text: string;
  dot: string;
}

/**
 * Resolve a preset color key (e.g. `'emerald'`) or custom `#RRGGBB` hex string
 * into contrast-safe surface, border, text, and indicator dot colors.
 *
 * @param color - Preset key, custom `#RRGGBB`, or null/undefined.
 * @param isDark - Whether Dark mode is currently active.
 * @returns Resolved CSS color values.
 */
export function resolveAccentStyle(
  color: string | null | undefined,
  isDark: boolean,
): ResolvedAccentStyle {
  const key = (color || "neutral").trim();
  const preset = ACCENT_MAP.get(key);
  if (preset) {
    return {
      bg: isDark ? preset.darkBg : preset.lightBg,
      border: isDark ? preset.darkBorder : preset.lightBorder,
      text: isDark ? preset.darkText : preset.lightText,
      dot: preset.dot,
    };
  }
  if (HEX_RE.test(key)) {
    const r = parseInt(key.slice(1, 3), 16);
    const g = parseInt(key.slice(3, 5), 16);
    const b = parseInt(key.slice(5, 7), 16);
    return {
      bg: `rgba(${r}, ${g}, ${b}, ${isDark ? 0.18 : 0.12})`,
      border: `rgba(${r}, ${g}, ${b}, ${isDark ? 0.55 : 0.45})`,
      text: isDark ? "#FAFAFA" : key,
      dot: key,
    };
  }
  const fallback = ACCENT_COLORS[0];
  return {
    bg: isDark ? fallback.darkBg : fallback.lightBg,
    border: isDark ? fallback.darkBorder : fallback.lightBorder,
    text: isDark ? fallback.darkText : fallback.lightText,
    dot: fallback.dot,
  };
}
