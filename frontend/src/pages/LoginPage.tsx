import { FormEvent, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import I18nForm from "../components/I18nForm";
import { useI18n } from "../i18n";
import { useAuth } from "../state/auth";
import * as api from "../api/client";

export default function LoginPage() {
  const { t } = useI18n();
  const { login } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const next = params.get("next") || "/";
  const sellFlow = next === "/sell" || next.startsWith("/sell?");
  const [email, setEmail] = useState("demo@example.com");
  const [password, setPassword] = useState("demo12345");
  const [error, setError] = useState<string | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const [devLink, setDevLink] = useState<string | null>(null);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setInfo(null);
    setDevLink(null);
    try {
      await login(email, password);
      navigate(next.startsWith("/") ? next : "/");
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      setError(msg);
      if (msg.toLowerCase().includes("not verified") || msg.toLowerCase().includes("email not verified")) {
        setInfo(t("auth.unverified"));
      }
    }
  }

  async function onResend() {
    setError(null);
    try {
      const res = await api.resendVerification(email);
      setInfo(res.message);
      if (res.action_url) setDevLink(res.action_url);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  return (
    <I18nForm
      onSubmit={onSubmit}
      className="mx-auto max-w-md space-y-3 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
    >
      <h1 className="font-display text-2xl font-bold">{t("auth.loginTitle")}</h1>
      <p className="text-sm text-slate-600">{sellFlow ? t("auth.loginSellHint") : t("auth.loginHint")}</p>
      <input
        className="w-full rounded-xl border border-slate-200 px-3 py-2"
        type="email"
        placeholder={t("auth.email")}
        value={email}
        onChange={(e) => setEmail(e.target.value)}
        required
      />
      <input
        className="w-full rounded-xl border border-slate-200 px-3 py-2"
        type="password"
        placeholder={t("auth.password")}
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        required
        minLength={8}
      />
      {error && <p className="break-all text-sm text-red-600">{error}</p>}
      {info && <p className="text-sm text-slate-700">{info}</p>}
      {devLink && (
        <p className="text-sm">
          <a href={devLink} className="font-medium text-accent hover:underline">
            {t("auth.devVerifyLink")}
          </a>
        </p>
      )}
      <button type="submit" className="w-full rounded-xl bg-accent py-2 font-medium text-white">
        {t("auth.loginSubmit")}
      </button>
      <div className="flex flex-col gap-2 text-center text-sm text-slate-600">
        <button type="button" className="underline" onClick={onResend}>
          {t("auth.resend")}
        </button>
        <Link to="/forgot-password" className="underline">
          {t("auth.forgot")}
        </Link>
        <Link to={`/register${next !== "/" ? `?next=${encodeURIComponent(next)}` : ""}`} className="underline">
          {t("auth.noAccount")}
        </Link>
      </div>
    </I18nForm>
  );
}
