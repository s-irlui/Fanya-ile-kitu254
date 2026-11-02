import { AuthProvider, RequireAuth } from "./Auth";
import ResetPassword from "./pages/ResetPassword";
import { BrowserRouter, Routes, Route } from "react-router-dom";

import MainLayout from "./layouts/MainLayout";

import Home from "./pages/Home";
import Explore from "./pages/Explore";
import CreatorProfile from "./pages/CreatorProfile";
import Login from "./pages/Login";
import Signup from "./pages/Signup";
import ForgotPassword from "./pages/ForgotPassword";
import Dashboard from "./pages/Dashboard";
import Transactions from "./pages/Transactions";
import EditProfile from "./pages/EditProfile";
import Settings from "./pages/Settings";

function App() {
  return (
    <BrowserRouter>
      <AuthProvider><Routes>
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
          <Route path="/home" element={<Home />} />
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
      </Routes></AuthProvider>
    </BrowserRouter>
  );
}

export default App;