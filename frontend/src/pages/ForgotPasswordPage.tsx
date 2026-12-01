import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import * as api from "../api/client";
import I18nForm from "../components/I18nForm";
import { useI18n } from "../i18n";

export default function ForgotPasswordPage() {
  const { t } = useI18n();
  const [email, setEmail] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{ message: string; action_url?: string | null } | null>(null);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const res = await api.forgotPassword(email);
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <I18nForm
      onSubmit={onSubmit}
      className="mx-auto max-w-md space-y-3 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
    >
      <h1 className="font-display text-2xl font-bold">{t("auth.forgotTitle")}</h1>
      <p className="text-sm text-slate-600">{t("auth.forgotHint")}</p>
      <input
        className="w-full rounded-xl border border-slate-200 px-3 py-2"
        type="email"
        placeholder={t("auth.email")}
        value={email}
        onChange={(e) => setEmail(e.target.value)}
        required
      />
      {error && <p className="text-sm text-red-600">{error}</p>}
      {result && (
        <div className="space-y-2 text-sm text-slate-700">
          <p>{result.message}</p>
          {result.action_url && (
            <a href={result.action_url} className="font-medium text-accent hover:underline">
              {t("auth.devResetLink")}
            </a>
          )}
        </div>
      )}
      <button type="submit" className="w-full rounded-xl bg-accent py-2 font-medium text-white">
        {t("auth.forgotSubmit")}
      </button>
      <Link to="/login" className="block text-center text-sm text-slate-600 underline">
        {t("auth.backLogin")}
      </Link>
    </I18nForm>
  );
}
