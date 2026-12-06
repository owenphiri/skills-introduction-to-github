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
import Markets from "./pages/Markets";
import Signals from "./pages/Signals";
import PropFirms from "./pages/PropFirms";
import Brokers from "./pages/Brokers";
import AUM from "./pages/AUM";
import RealEstate from "./pages/RealEstate";
import RealEstateProperty from "./pages/RealEstateProperty";
import AdminRealEstate from "./pages/AdminRealEstate";
import Products from "./pages/Products";
import Academy from "./pages/Academy";
import Scanner from "./pages/Scanner";
import Competition from "./pages/Competition";
import Store from "./pages/Store";
import Pay from "./pages/Pay";
import Wallet from "./pages/Wallet";
import Vision from "./pages/Vision";
import Patterns from "./pages/Patterns";
import TopDown from "./pages/TopDown";
import Success from "./pages/Success";
import Sentiment from "./pages/Sentiment";
import Live from "./pages/Live";
import Resources from "./pages/Resources";
import Community from "./pages/Community";
import Travel from "./pages/Travel";
import Dashboard from "./pages/Dashboard";
import Sitemap from "./pages/Sitemap";
import About from "./pages/About";
import Support from "./pages/Support";
import Contact from "./pages/Contact";
import Privacy from "./pages/Privacy";
import Terms from "./pages/Terms";
import Security from "./pages/Security";
import RiskDisclosure from "./pages/RiskDisclosure";
import PitchDeck from "./pages/PitchDeck";
import Careers from "./pages/Careers";
import CSR from "./pages/CSR";
import Foundation from "./pages/Foundation";
import Press from "./pages/Press";
import TV from "./pages/TV";
import Media from "./pages/Media";
import Podcast from "./pages/Podcast";
import Blog from "./pages/Blog";
import Offers from "./pages/Offers";
import Awards from "./pages/Awards";
import FAQ from "./pages/FAQ";
import Journal from "./pages/Journal";
import Calculators from "./pages/Calculators";
import EAs from "./pages/EAs";
import SignalsPro from "./pages/SignalsPro";
import Autopilot from "./pages/Autopilot";
import Desk from "./pages/Desk";
import AdminSignals from "./pages/AdminSignals";
import AdminCoins from "./pages/AdminCoins";
import AdminResults from "./pages/AdminResults";
import Referrals from "./pages/Referrals";
import AdminAnalytics from "./pages/AdminAnalytics";

import Login from "./pages/Login";
import Signup from "./pages/Signup";
import Forgot from "./pages/Forgot";
import Reset from "./pages/Reset";
import Pricing from "./pages/Pricing";
import Account from "./pages/Account";
import Terminal from "./pages/Terminal";
// Copilot pulls in the charting library, so it loads on demand.
const Copilot = lazy(() => import("./pages/Copilot"));
const StrategyBuilder = lazy(() => import("./pages/StrategyBuilder"));
import Trade from "./pages/Trade";
import Reconciliation from "./pages/Reconciliation";
import Verify from "./pages/Verify";
import Kyc from "./pages/Kyc";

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
      </BrowserRouter>
    </AuthProvider>
    </LanguageProvider>
    </BrandProvider>
    </ErrorBoundary>
  );
}
