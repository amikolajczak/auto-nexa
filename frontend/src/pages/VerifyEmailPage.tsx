import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import * as api from "../api/client";
import { useI18n } from "../i18n";

export default function VerifyEmailPage() {
  const { t } = useI18n();
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [message, setMessage] = useState(t("auth.verifying"));
  const [ok, setOk] = useState(false);

  useEffect(() => {
    if (!token) {
      setMessage(t("auth.noToken"));
      return;
    }
    api
      .verifyEmail(token)
      .then((res) => {
        setOk(true);
        setMessage(res.message);
      })
      .catch((e) => setMessage(e instanceof Error ? e.message : String(e)));
  }, [token, t]);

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
