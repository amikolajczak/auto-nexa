import { useEffect, useMemo, useRef, useState } from "react";
import type { EquipmentCategory } from "../api/client";
import { useCatalogLabel, useI18n } from "../i18n";

type Props = {
  categories: EquipmentCategory[];
  value: string[];
  onChange: (next: string[]) => void;
  className?: string;
  placeholder?: string;
};

export default function EquipmentPicker({
  categories,
  value,
  onChange,
  className = "",
  placeholder,
}: Props) {
  const { t } = useI18n();
  const catLabel = useCatalogLabel();
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);
  const ph = placeholder ?? t("equip.placeholder");

  const selectedLabels = useMemo(
    () => value.map((v) => catLabel("equip", v)),
    [value, catLabel],
  );

  useEffect(() => {
    function onDocClick(e: MouseEvent) {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    }
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", onDocClick);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("mousedown", onDocClick);
      document.removeEventListener("keydown", onKey);
    };
  }, []);

  function toggle(optionValue: string, exclusiveValues: string[]) {
    const selected = new Set(value);
    if (selected.has(optionValue)) {
      selected.delete(optionValue);
    } else {
      if (exclusiveValues.length) {
        for (const v of exclusiveValues) selected.delete(v);
      }
      selected.add(optionValue);
    }
    onChange([...selected]);
  }

  const summary =
    selectedLabels.length === 0
      ? ph
      : selectedLabels.length <= 2
        ? selectedLabels.join(", ")
        : `${selectedLabels.slice(0, 2).join(", ")} +${selectedLabels.length - 2}`;

  return (
    <div ref={rootRef} className={`relative ${className}`}>
      <button
        type="button"
        className="flex w-full items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-left text-sm"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
      >
        <span className={selectedLabels.length ? "text-slate-800" : "text-slate-400"}>{summary}</span>
        <span className="text-slate-400">{open ? "▴" : "▾"}</span>
      </button>

      {open && (
        <div className="absolute z-30 mt-1 max-h-80 w-full min-w-[16rem] overflow-y-auto rounded-xl border border-slate-200 bg-white p-3 shadow-lg">
          {categories.map((cat) => {
            const exclusiveValues = cat.exclusive ? cat.options.map((o) => o.value) : [];
            return (
              <div key={cat.id} className="mb-3 last:mb-0">
                <p className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  {catLabel("equipCat", cat.id, cat.label)}
                </p>
                <div className="space-y-1">
                  {cat.options.map((opt) => {
                    const checked = value.includes(opt.value);
                    return (
                      <label
                        key={opt.value}
                        className="flex cursor-pointer items-center gap-2 rounded-lg px-1 py-0.5 text-sm hover:bg-slate-50"
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggle(opt.value, exclusiveValues)}
                        />
                        {catLabel("equip", opt.value, opt.label)}
                      </label>
                    );
                  })}
                </div>
              </div>
            );
          })}
          {value.length > 0 && (
            <button
              type="button"
              className="mt-1 text-xs font-medium text-accent underline-offset-2 hover:underline"
              onClick={() => onChange([])}
            >
              {t("equip.clear")}
            </button>
          )}
        </div>
      )}
    </div>
  );
}

export function equipmentLabel(value: string, categories: EquipmentCategory[]): string {
  for (const cat of categories) {
    const hit = cat.options.find((o) => o.value === value);
    if (hit) return hit.label;
  }
  return value;
}
