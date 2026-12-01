import { FormEvent, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import * as api from "../api/client";
import I18nForm from "../components/I18nForm";
import { useI18n } from "../i18n";

export default function ResetPasswordPage() {
  const { t } = useI18n();
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const navigate = useNavigate();
  const [password, setPassword] = useState("");
  const [passwordConfirm, setPasswordConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!token) {
      setError(t("auth.noToken"));
      return;
    }
    if (password !== passwordConfirm) {
      setError(t("auth.passwordMismatch"));
      return;
    }
    try {
      await api.resetPassword(token, password, passwordConfirm);
      navigate("/login");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <I18nForm
      onSubmit={onSubmit}
      className="mx-auto max-w-md space-y-3 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
    >
      <h1 className="font-display text-2xl font-bold">{t("auth.resetTitle")}</h1>
      <input
        className="w-full rounded-xl border border-slate-200 px-3 py-2"
        type="password"
        placeholder={t("auth.newPassword")}
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        required
        minLength={8}
      />
      <input
        className="w-full rounded-xl border border-slate-200 px-3 py-2"
        type="password"
        placeholder={t("auth.passwordConfirm")}
        value={passwordConfirm}
        onChange={(e) => setPasswordConfirm(e.target.value)}
        required
        minLength={8}
      />
      {error && <p className="break-all text-sm text-red-600">{error}</p>}
      <button type="submit" className="w-full rounded-xl bg-accent py-2 font-medium text-white">
        {t("auth.savePassword")}
      </button>
      <Link to="/login" className="block text-center text-sm text-slate-600 underline">
        {t("auth.backLogin")}
      </Link>
    </I18nForm>
  );
}
