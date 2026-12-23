import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import * as api from "../api/client";
import { useI18n } from "../i18n";

type Outcome = { ok: boolean; message: string; code?: string };

export default function VerifyEmailPage() {
  const { t } = useI18n();
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  // The token is single-use: send it once, even when the effect runs again
  // (StrictMode remount, language switch).
  const sentFor = useRef<string | null>(null);

  useEffect(() => {
    if (!token || sentFor.current === token) return;
    sentFor.current = token;
    api.verifyEmail(token).then(
      (res) => setOutcome({ ok: true, message: res.message, code: res.code }),
      (e) => setOutcome({ ok: false, message: e instanceof Error ? e.message : String(e) }),
    );
  }, [token]);

  const ok = outcome?.ok ?? false;
  const message = !token
    ? t("auth.noToken")
    : outcome
      ? outcome.code
        ? t(`message.${outcome.code}`, undefined, outcome.message)
        : outcome.message
      : t("auth.verifying");

  return (
    <div className="mx-auto max-w-md space-y-3 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
      <h1 className="font-display text-2xl font-bold">{t("auth.verifyTitle")}</h1>
      <p className={`text-sm ${ok ? "text-slate-700" : "text-red-600"}`}>{message}</p>
      {ok && (
        <Link to="/login" className="inline-block rounded-xl bg-accent px-4 py-2 text-sm font-medium text-white">
          {t("auth.loginLink")}
        </Link>
      )}
    </div>
  );
}
