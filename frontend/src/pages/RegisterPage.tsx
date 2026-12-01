import { FormEvent, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import * as api from "../api/client";
import I18nForm from "../components/I18nForm";
import { useI18n } from "../i18n";

export default function RegisterPage() {
  const { t } = useI18n();
  const [params] = useSearchParams();
  const next = params.get("next") || "/";
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [passwordConfirm, setPasswordConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState<{ message: string; verify_url?: string | null } | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (password !== passwordConfirm) {
      setError(t("auth.passwordMismatch"));
      return;
    }
    setBusy(true);
    try {
      const res = await api.register({
        first_name: firstName,
        last_name: lastName,
        email,
        phone,
        password,
        password_confirm: passwordConfirm,
      });
      setDone(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  }

  if (done) {
    return (
      <div className="mx-auto max-w-md space-y-3 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <h1 className="font-display text-2xl font-bold">{t("auth.checkEmail")}</h1>
        <p className="text-sm text-slate-700">{done.message}</p>
        <p className="text-sm text-slate-600">{t("auth.sentTo", { email })}</p>
        {done.verify_url && (
          <p className="text-sm">
            {t("auth.devLinkHint")}{" "}
            <a href={done.verify_url} className="font-medium text-accent hover:underline">
              {t("auth.confirmAccount")}
            </a>
          </p>
        )}
        <Link
          to={`/login${next !== "/" ? `?next=${encodeURIComponent(next)}` : ""}`}
          className="inline-block rounded-xl bg-accent px-4 py-2 text-sm font-medium text-white"
        >
          {t("auth.goLogin")}
        </Link>
      </div>
    );
  }

  return (
    <I18nForm
      onSubmit={onSubmit}
      className="mx-auto max-w-md space-y-3 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
    >
      <h1 className="font-display text-2xl font-bold">{t("auth.registerTitle")}</h1>
      <p className="text-sm text-slate-600">{t("auth.registerHint")}</p>
      <div className="grid gap-3 sm:grid-cols-2">
        <input
          className="w-full rounded-xl border border-slate-200 px-3 py-2"
          placeholder={t("auth.firstName")}
          value={firstName}
          onChange={(e) => setFirstName(e.target.value)}
          required
        />
        <input
          className="w-full rounded-xl border border-slate-200 px-3 py-2"
          placeholder={t("auth.lastName")}
          value={lastName}
          onChange={(e) => setLastName(e.target.value)}
          required
        />
      </div>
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
        type="tel"
        placeholder={t("auth.phone")}
        value={phone}
        onChange={(e) => setPhone(e.target.value)}
        required
      />
      <input
        className="w-full rounded-xl border border-slate-200 px-3 py-2"
        type="password"
        placeholder={t("auth.passwordMin")}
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
      <button
        type="submit"
        disabled={busy}
        className="w-full rounded-xl bg-accent py-2 font-medium text-white disabled:opacity-50"
      >
        {t("auth.createAccount")}
      </button>
      <p className="text-center text-sm text-slate-600">
        {t("auth.haveAccountShort")}{" "}
        <Link to={`/login${next !== "/" ? `?next=${encodeURIComponent(next)}` : ""}`} className="underline">
          {t("auth.loginLink")}
        </Link>
      </p>
    </I18nForm>
  );
}
