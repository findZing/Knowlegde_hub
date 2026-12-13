/**
 * Reusable 12-color Accent Picker + Neutral + Custom Hex input.
 */

"use client";

import React from "react";
import { ACCENT_COLORS } from "@/lib/colors";

interface ColorPickerProps {
  value: string;
  onChange: (color: string) => void;
  compact?: boolean;
}

/**
 * Compact palette allowing users to choose among 12 adaptive accent colors,
 * monochrome neutral, or a custom `#RRGGBB` hex color.
 *
 * @param props.value - Currently selected preset key or hex color.
 * @param props.onChange - Callback emitted when color changes.
 * @param props.compact - Render smaller swatches for inline toolbars.
 */
export function ColorPicker({ value, onChange, compact = false }: ColorPickerProps) {
  const isCustomHex = /^#[0-9a-fA-F]{6}$/.test(value);

  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {ACCENT_COLORS.map((c) => {
        const selected = value === c.key;
        return (
          <button
            key={c.key}
            type="button"
            title={c.label}
            aria-label={c.label}
            onClick={() => onChange(c.key)}
            className={`rounded-full transition-transform hover:scale-110 ${
              compact ? "h-4 w-4" : "h-5 w-5"
            } ${selected ? "ring-2 ring-[var(--text-primary)] ring-offset-2 ring-offset-[var(--bg-canvas)]" : ""}`}
            style={{ backgroundColor: c.dot }}
          />
        );
      })}
      <label
        title="Custom Hex Color"
        className={`relative flex cursor-pointer items-center justify-center rounded-full border border-dashed border-[var(--border-strong)] ${
          compact ? "h-4 w-4" : "h-5 w-5"
        } ${isCustomHex ? "ring-2 ring-[var(--text-primary)] ring-offset-2 ring-offset-[var(--bg-canvas)]" : ""}`}
        style={isCustomHex ? { backgroundColor: value } : undefined}
      >
        {!isCustomHex ? <span className="text-[9px] text-[var(--text-muted)]">#</span> : null}
        <input
          type="color"
          value={isCustomHex ? value : "#2563eb"}
          onChange={(e) => onChange(e.target.value)}
          className="sr-only"
        />
      </label>
    </div>
  );
}
