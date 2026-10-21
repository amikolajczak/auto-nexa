import { type FormEvent, type FormHTMLAttributes, type ReactNode } from "react";
import { useI18n } from "../i18n";

type Props = FormHTMLAttributes<HTMLFormElement> & {
  children: ReactNode;
};

function isValidatable(
  el: EventTarget | null,
): el is HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement {
  return (
    el instanceof HTMLInputElement ||
    el instanceof HTMLSelectElement ||
    el instanceof HTMLTextAreaElement
  );
}

/** Native browser validation bubbles ignore page i18n — setCustomValidity fixes that. */
export default function I18nForm({ children, onInvalid, onInput, onChange, ...rest }: Props) {
  const { t } = useI18n();

  function handleInvalidCapture(e: FormEvent<HTMLFormElement>) {
    const el = e.target;
    if (!isValidatable(el)) return;
    if (el.validity.valid) {
      el.setCustomValidity("");
      return;
    }
    if (el.validity.valueMissing) {
      el.setCustomValidity(t("validation.required"));
    } else if (el.validity.typeMismatch) {
      el.setCustomValidity(t("validation.typeMismatch"));
    } else if (el.validity.tooShort) {
      el.setCustomValidity(t("validation.tooShort"));
    } else if (el.validity.rangeUnderflow || el.validity.rangeOverflow || el.validity.stepMismatch) {
      el.setCustomValidity(t("validation.range"));
    } else if (el.validity.patternMismatch) {
      el.setCustomValidity(t("validation.pattern"));
    } else {
      el.setCustomValidity(t("validation.invalid"));
    }
    onInvalid?.(e);
  }

  function clearCustom(e: FormEvent<HTMLFormElement>) {
    const el = e.target;
    if (isValidatable(el)) el.setCustomValidity("");
  }

  return (
    <form
      {...rest}
      onInvalidCapture={handleInvalidCapture}
      onInput={(e) => {
        clearCustom(e);
        onInput?.(e);
      }}
      onChange={(e) => {
        clearCustom(e);
        onChange?.(e);
      }}
    >
      {children}
    </form>
  );
}
