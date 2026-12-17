import { lazy, Suspense } from "react";
import { AuthProvider, RequireAuth, RequireAdmin } from "./Auth";
const ResetPassword = lazy(() => import("./pages/ResetPassword"));
import { BrowserRouter, Routes, Route } from "react-router-dom";

import MainLayout from "./layouts/MainLayout";

const Home = lazy(() => import("./pages/Home"));
const Explore = lazy(() => import("./pages/Explore"));
const CreatorProfile = lazy(() => import("./pages/CreatorProfile"));
const Login = lazy(() => import("./pages/Login"));
const Signup = lazy(() => import("./pages/Signup"));
const ForgotPassword = lazy(() => import("./pages/ForgotPassword"));
const Dashboard = lazy(() => import("./pages/Dashboard"));
const Transactions = lazy(() => import("./pages/Transactions"));
const EditProfile = lazy(() => import("./pages/EditProfile"));
const Settings = lazy(() => import("./pages/Settings"));
const CreatorTools = lazy(() => import("./pages/CreatorTools"));
const VerifyEmail = lazy(() => import("./pages/VerifyEmail"));
const Help = lazy(() => import("./pages/Help"));
const Policies = lazy(() => import("./pages/Policies"));
const AdminDashboard = lazy(() => import("./pages/AdminDashboard"));
const NotFound = lazy(() => import("./pages/NotFound"));

function App() {
  return (
    <BrowserRouter>
      <AuthProvider><Suspense fallback={<main className="tools-page" role="status">Loading…</main>}><Routes>
        <Route path="/reset-password" element={<ResetPassword />} />
        <Route path="/" element={<MainLayout />}><Route index element={<Home />} /></Route>
        <Route path="/login" element={<Login />} />
        <Route path="/signup" element={<Signup />} />
        <Route
          path="/forgot-password"
          element={<ForgotPassword />}
        />

        {/* MAIN APP */}
        <Route element={<MainLayout />}>
          <Route path="/admin" element={<RequireAdmin><AdminDashboard /></RequireAdmin>} />
          <Route path="*" element={<NotFound />} />
          <Route path="/home" element={<Home />} />
          <Route path="/faq" element={<Help />} />
          <Route path="/terms" element={<Policies kind="terms" />} />
          <Route path="/privacy" element={<Policies kind="privacy" />} />
          <Route path="/verify-email" element={<RequireAuth><VerifyEmail /></RequireAuth>} />
          <Route path="/dashboard/tools" element={<RequireAuth><CreatorTools /></RequireAuth>} />
          <Route path="/explore" element={<Explore />} />

          <Route
            path="/u/:username"
            element={<CreatorProfile />}
          />

          <Route
            path="/dashboard"
            element={<RequireAuth><Dashboard /></RequireAuth>}
          />

          <Route
            path="/dashboard/transactions"
            element={<RequireAuth><Transactions /></RequireAuth>}
          />

          <Route
            path="/dashboard/profile"
            element={<RequireAuth><EditProfile /></RequireAuth>}
          />

          <Route
            path="/dashboard/settings"
            element={<RequireAuth><Settings /></RequireAuth>}
          />
        </Route>
      </Routes></Suspense></AuthProvider>
    </BrowserRouter>
  );
}

export default App;