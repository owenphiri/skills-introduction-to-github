// src/App.jsx
// VoltexAI - Top-level router + AuthProvider wrap.

import { lazy, Suspense } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { LanguageProvider } from "./i18n";
import { BrandProvider } from "./contexts/BrandContext";
import { AuthProvider } from "./contexts/AuthContext";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { SocialProof } from "./components/SocialProof";
import { SocialRail } from "./components/Social";
import { PromoModal } from "./components/PromoModal";
import { ReferralCapture } from "./components/ReferralCapture";
import { CookieConsent } from "./components/CookieConsent";
import { CommandBar } from "./components/CommandBar";

import Landing from "./pages/Landing";
const Markets = lazy(() => import("./pages/Markets"));
const Signals = lazy(() => import("./pages/Signals"));
const PropFirms = lazy(() => import("./pages/PropFirms"));
const Brokers = lazy(() => import("./pages/Brokers"));
const AUM = lazy(() => import("./pages/AUM"));
const RealEstate = lazy(() => import("./pages/RealEstate"));
const RealEstateProperty = lazy(() => import("./pages/RealEstateProperty"));
const AdminRealEstate = lazy(() => import("./pages/AdminRealEstate"));
const Products = lazy(() => import("./pages/Products"));
const Academy = lazy(() => import("./pages/Academy"));
const Scanner = lazy(() => import("./pages/Scanner"));
const Competition = lazy(() => import("./pages/Competition"));
const Store = lazy(() => import("./pages/Store"));
const Pay = lazy(() => import("./pages/Pay"));
const Wallet = lazy(() => import("./pages/Wallet"));
const Vision = lazy(() => import("./pages/Vision"));
const Patterns = lazy(() => import("./pages/Patterns"));
const TopDown = lazy(() => import("./pages/TopDown"));
const Success = lazy(() => import("./pages/Success"));
const Sentiment = lazy(() => import("./pages/Sentiment"));
const Live = lazy(() => import("./pages/Live"));
const Resources = lazy(() => import("./pages/Resources"));
const Community = lazy(() => import("./pages/Community"));
const Travel = lazy(() => import("./pages/Travel"));
const Dashboard = lazy(() => import("./pages/Dashboard"));
const Sitemap = lazy(() => import("./pages/Sitemap"));
const About = lazy(() => import("./pages/About"));
const Support = lazy(() => import("./pages/Support"));
const Contact = lazy(() => import("./pages/Contact"));
const Privacy = lazy(() => import("./pages/Privacy"));
const Terms = lazy(() => import("./pages/Terms"));
const Security = lazy(() => import("./pages/Security"));
const RiskDisclosure = lazy(() => import("./pages/RiskDisclosure"));
const PitchDeck = lazy(() => import("./pages/PitchDeck"));
const Careers = lazy(() => import("./pages/Careers"));
const CSR = lazy(() => import("./pages/CSR"));
const Foundation = lazy(() => import("./pages/Foundation"));
const Press = lazy(() => import("./pages/Press"));
const TV = lazy(() => import("./pages/TV"));
const Media = lazy(() => import("./pages/Media"));
const Podcast = lazy(() => import("./pages/Podcast"));
const Blog = lazy(() => import("./pages/Blog"));
const Offers = lazy(() => import("./pages/Offers"));
const Awards = lazy(() => import("./pages/Awards"));
const FAQ = lazy(() => import("./pages/FAQ"));
const Journal = lazy(() => import("./pages/Journal"));
const Calculators = lazy(() => import("./pages/Calculators"));
const EAs = lazy(() => import("./pages/EAs"));
const SignalsPro = lazy(() => import("./pages/SignalsPro"));
const Autopilot = lazy(() => import("./pages/Autopilot"));
const Desk = lazy(() => import("./pages/Desk"));
const AdminSignals = lazy(() => import("./pages/AdminSignals"));
const AdminCoins = lazy(() => import("./pages/AdminCoins"));
const AdminResults = lazy(() => import("./pages/AdminResults"));
const Referrals = lazy(() => import("./pages/Referrals"));
const AdminAnalytics = lazy(() => import("./pages/AdminAnalytics"));

const Login = lazy(() => import("./pages/Login"));
const Signup = lazy(() => import("./pages/Signup"));
const Forgot = lazy(() => import("./pages/Forgot"));
const Reset = lazy(() => import("./pages/Reset"));
const Pricing = lazy(() => import("./pages/Pricing"));
const Account = lazy(() => import("./pages/Account"));
const Terminal = lazy(() => import("./pages/Terminal"));
// Copilot pulls in the charting library, so it loads on demand.
const Copilot = lazy(() => import("./pages/Copilot"));
const StrategyBuilder = lazy(() => import("./pages/StrategyBuilder"));
const Trade = lazy(() => import("./pages/Trade"));
const Reconciliation = lazy(() => import("./pages/Reconciliation"));
const Verify = lazy(() => import("./pages/Verify"));
const Kyc = lazy(() => import("./pages/Kyc"));

import "./voltexai.css";

export default function App() {
  return (
    <ErrorBoundary>
    <BrandProvider>
    <LanguageProvider>
    <AuthProvider>
      <BrowserRouter>
        <SocialProof />
        <SocialRail />
        <PromoModal />
        <ReferralCapture />
        <CookieConsent />
        <CommandBar />
        <Suspense fallback={<div className="vx-route-loading" role="status">Loading…</div>}>
        <Routes>
          {/* Public marketing + data surfaces */}
          <Route path="/" element={<Landing />} />
          <Route path="/markets" element={<Markets />} />
          <Route path="/signals" element={<Signals />} />
          <Route path="/prop-firms" element={<PropFirms />} />
          <Route path="/brokers" element={<Brokers />} />
          <Route path="/aum" element={<AUM />} />
          <Route path="/real-estate" element={<RealEstate />} />
          <Route path="/real-estate/:id" element={<RealEstateProperty />} />
          <Route path="/products" element={<Products />} />
          <Route path="/academy" element={<Academy />} />
          <Route path="/scanner" element={<Scanner />} />
          <Route path="/competition" element={<Competition />} />
          <Route path="/store" element={<Store />} />
          <Route path="/pay" element={<Pay />} />
          <Route path="/coin" element={<Wallet />} />
          <Route path="/vision" element={<Vision />} />
          <Route path="/patterns" element={<Patterns />} />
          <Route path="/topdown" element={<TopDown />} />
          <Route path="/success" element={<Success />} />
          <Route path="/sentiment" element={<Sentiment />} />
          <Route path="/live" element={<Live />} />
          <Route path="/resources" element={<Resources />} />
          <Route path="/community" element={<Community />} />
          <Route path="/travel" element={<Travel />} />
          <Route path="/dashboard" element={<Dashboard />} />

          {/* Company & media */}
          <Route path="/sitemap" element={<Sitemap />} />
          <Route path="/support" element={<Support />} />
          <Route path="/contact" element={<Contact />} />
          <Route path="/privacy" element={<Privacy />} />
          <Route path="/terms" element={<Terms />} />
          <Route path="/security" element={<Security />} />
          <Route path="/risk-disclosure" element={<RiskDisclosure />} />
          <Route path="/about" element={<About />} />
          <Route path="/pitch" element={<PitchDeck />} />
          <Route path="/careers" element={<Careers />} />
          <Route path="/csr" element={<CSR />} />
          <Route path="/foundation" element={<Foundation />} />
          <Route path="/press" element={<Press />} />
          <Route path="/tv" element={<TV />} />
          <Route path="/media" element={<Media />} />
          <Route path="/podcast" element={<Podcast />} />
          <Route path="/blog" element={<Blog />} />
          <Route path="/offers" element={<Offers />} />
          <Route path="/awards" element={<Awards />} />
          <Route path="/faq" element={<FAQ />} />
          <Route path="/calculators" element={<Calculators />} />
          <Route path="/eas" element={<EAs />} />
          <Route path="/pro-signals" element={<SignalsPro />} />
          <Route path="/autopilot" element={<Autopilot />} />
          <Route path="/desk" element={<Desk />} />

          {/* Auth */}
          <Route path="/login" element={<Login />} />
          <Route path="/signup" element={<Signup />} />
          <Route path="/forgot" element={<Forgot />} />
          <Route path="/reset" element={<Reset />} />
          <Route path="/verify" element={<Verify />} />
          <Route path="/pricing" element={<Pricing />} />

          {/* Protected */}
          <Route
            path="/copilot"
            element={
              <ProtectedRoute>
                <Suspense fallback={<div className="vx-container vx-muted">Loading the Copilot…</div>}>
                  <Copilot />
                </Suspense>
              </ProtectedRoute>
            }
          />
          <Route
            path="/strategy-builder"
            element={
              <ProtectedRoute>
                <Suspense fallback={<div className="vx-container vx-muted">Loading the Strategy Builder…</div>}>
                  <StrategyBuilder />
                </Suspense>
              </ProtectedRoute>
            }
          />
          <Route
            path="/terminal"
            element={
              <ProtectedRoute>
                <Terminal />
              </ProtectedRoute>
            }
          />
          <Route
            path="/trade"
            element={
              <ProtectedRoute>
                <Trade />
              </ProtectedRoute>
            }
          />
          <Route
            path="/journal"
            element={
              <ProtectedRoute>
                <Journal />
              </ProtectedRoute>
            }
          />
          <Route
            path="/reconciliation"
            element={
              <ProtectedRoute>
                <Reconciliation />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/signals"
            element={
              <ProtectedRoute>
                <AdminSignals />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/analytics"
            element={
              <ProtectedRoute>
                <AdminAnalytics />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/coins"
            element={
              <ProtectedRoute>
                <AdminCoins />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/real-estate"
            element={
              <ProtectedRoute>
                <AdminRealEstate />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/results"
            element={
              <ProtectedRoute>
                <AdminResults />
              </ProtectedRoute>
            }
          />
          <Route
            path="/kyc"
            element={
              <ProtectedRoute>
                <Kyc />
              </ProtectedRoute>
            }
          />
          <Route
            path="/referrals"
            element={
              <ProtectedRoute>
                <Referrals />
              </ProtectedRoute>
            }
          />
          <Route
            path="/account"
            element={
              <ProtectedRoute>
                <Account />
              </ProtectedRoute>
            }
          />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
        </Suspense>
      </BrowserRouter>
    </AuthProvider>
    </LanguageProvider>
    </BrandProvider>
    </ErrorBoundary>
  );
}
