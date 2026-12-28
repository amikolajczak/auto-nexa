import { useCallback, useState } from "react";
import { Link, Navigate, Route, Routes, useSearchParams } from "react-router";
import CopilotPanel from "./components/CopilotPanel";
import { useI18n, type Lang } from "./i18n";
import { useAuth } from "./state/auth";
import HomePage from "./pages/HomePage";
import ListingDetailPage from "./pages/ListingDetailPage";
import SellPage from "./pages/SellPage";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import VerifyEmailPage from "./pages/VerifyEmailPage";
import ForgotPasswordPage from "./pages/ForgotPasswordPage";
import ResetPasswordPage from "./pages/ResetPasswordPage";
import MyListingsPage from "./pages/MyListingsPage";
import EditListingPage from "./pages/EditListingPage";

// The photos of the demo listings are CC BY / CC BY-SA: their authors are credited here.
const PHOTO_CREDITS_URL = "https://github.com/amikolajczak/auto-nexa/blob/main/assets/seed_cars/CREDITS.md";

function AuthRedirect() {
  const [params] = useSearchParams();
  const qs = params.toString();
  return <Navigate to={qs ? `/login?${qs}` : "/login"} replace />;
}

function loadCopilotOpen(): boolean {
  try {
    const raw = sessionStorage.getItem("ac_copilot_open");
    if (raw === null) return true;
    return raw === "1";
  } catch {
    return true;
  }
}

function LangSwitch() {
  const { lang, setLang, t } = useI18n();
  return (
    <div
      className="flex items-center rounded-full border border-slate-200 bg-slate-50 p-0.5 text-xs font-semibold"
      role="group"
      aria-label={t("nav.langAria")}
    >
      {(["pl", "en"] as Lang[]).map((code) => (
        <button
          key={code}
          type="button"
          onClick={() => setLang(code)}
          className={`rounded-full px-2.5 py-1 transition ${
            lang === code ? "bg-ink text-white" : "text-slate-600 hover:text-ink"
          }`}
        >
          {t(`nav.lang.${code}`)}
        </button>
      ))}
    </div>
  );
}

export default function App() {
  const { token, logout } = useAuth();
  const { t } = useI18n();
  const [copilotOpen, setCopilotOpen] = useState(loadCopilotOpen);

  const onOpenChange = useCallback((open: boolean) => {
    setCopilotOpen(open);
    try {
      sessionStorage.setItem("ac_copilot_open", open ? "1" : "0");
    } catch {
      /* ignore */
    }
  }, []);

  return (
    <div className="min-h-screen">
      <header className="fixed inset-x-0 top-0 z-50 border-b border-slate-200/80 bg-white/90 backdrop-blur">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4">
          <Link to="/" className="flex items-center" aria-label="Auto Nexa">
            <img
              src="/logo.png"
              alt="Auto Nexa"
              className="h-11 w-auto max-w-[280px] object-contain object-left sm:h-12 sm:max-w-[320px]"
            />
          </Link>
          <nav className="flex items-center gap-3 text-sm font-medium sm:gap-4">
            <LangSwitch />
            <Link to="/" className="hover:text-accent">
              {t("nav.listings")}
            </Link>
            <Link to="/sell" className="hover:text-accent">
              {t("nav.sell")}
            </Link>
            {token && (
              <Link to="/my-listings" className="hover:text-accent">
                {t("nav.myListings")}
              </Link>
            )}
            {token ? (
              <button type="button" onClick={logout} className="rounded-full bg-ink px-3 py-1.5 text-white">
                {t("nav.logout")}
              </button>
            ) : (
              <>
                <Link to="/register" className="hover:text-accent">
                  {t("nav.register")}
                </Link>
                <Link to="/login" className="rounded-full bg-accent px-3 py-1.5 text-white">
                  {t("nav.login")}
                </Link>
              </>
            )}
          </nav>
        </div>
      </header>
      <main className={`mx-auto max-w-6xl px-4 pb-6 pt-24 ${copilotOpen ? "lg:pr-[360px]" : ""}`}>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/listings/:id" element={<ListingDetailPage />} />
          <Route path="/sell" element={<SellPage />} />
          <Route path="/my-listings" element={<MyListingsPage />} />
          <Route path="/my-listings/:id/edit" element={<EditListingPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/verify-email" element={<VerifyEmailPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/reset-password" element={<ResetPasswordPage />} />
          <Route path="/auth" element={<AuthRedirect />} />
        </Routes>
      </main>
      <footer className={`mx-auto max-w-6xl px-4 pb-8 text-xs text-slate-500 ${copilotOpen ? "lg:pr-[360px]" : ""}`}>
        {t("footer.photos")}{" "}
        <a className="underline hover:text-slate-700" href={PHOTO_CREDITS_URL} target="_blank" rel="noreferrer">
          {t("footer.photoCredits")}
        </a>
      </footer>
      <CopilotPanel open={copilotOpen} onOpenChange={onOpenChange} />
    </div>
  );
}
