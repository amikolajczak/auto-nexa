import { useId, useRef, useState, type ChangeEvent } from "react";
import { useI18n } from "../i18n";

type Props = {
  accept?: string;
  multiple?: boolean;
  required?: boolean;
  disabled?: boolean;
  onChange: (files: FileList | null) => void;
  className?: string;
};

export default function FilePicker({
  accept = "image/jpeg,image/png,image/webp",
  multiple = false,
  required = false,
  disabled = false,
  onChange,
  className = "",
}: Props) {
  const { t } = useI18n();
  const id = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [names, setNames] = useState<string[]>([]);

  function handleChange(e: ChangeEvent<HTMLInputElement>) {
    const list = e.target.files;
    setNames(list ? Array.from(list).map((f) => f.name) : []);
    onChange(list);
  }

  const summary =
    names.length === 0
      ? t("common.noFileChosen")
      : names.length === 1
        ? names[0]
        : t("common.filesChosen", { count: names.length });

  return (
    <div className={`flex flex-wrap items-center gap-3 ${className}`}>
      <input
        ref={inputRef}
        id={id}
        type="file"
        accept={accept}
        multiple={multiple}
        required={required}
        disabled={disabled}
        className="sr-only"
        onChange={handleChange}
      />
      <button
        type="button"
        disabled={disabled}
        className="rounded-xl border border-slate-200 bg-white px-4 py-2 text-sm font-medium text-ink hover:bg-slate-50 disabled:opacity-50"
        onClick={() => inputRef.current?.click()}
      >
        {t("common.chooseFiles")}
      </button>
      <span className={`text-sm ${names.length ? "text-slate-700" : "text-slate-400"}`} aria-live="polite">
        {summary}
      </span>
    </div>
  );
}
