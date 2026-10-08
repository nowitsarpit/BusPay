import React from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import { ProtectedRoute } from "./components/layout/ProtectedRoute";
import { Layout } from "./components/layout/Layout";

// Admin Pages
import { Login } from "./pages/Login";
import { Dashboard } from "./pages/Dashboard";
import { Buses } from "./pages/Buses";
import { Devices } from "./pages/Devices";
import { Routes as RoutesPage } from "./pages/Routes";
import { Stops } from "./pages/Stops";
import { Trips } from "./pages/Trips";
import { Conductors } from "./pages/Conductors";
import { Fares } from "./pages/Fares";
import { Tickets } from "./pages/Tickets";
import { Payments } from "./pages/Payments";
import { LiveTracking } from "./pages/LiveTracking";
import { Reports } from "./pages/Reports";

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          {/* Public Auth */}
          <Route path="/login" element={<Login />} />

          {/* Protected Administrative Suite */}
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <Layout />
              </ProtectedRoute>
            }
          >
            <Route index element={<Dashboard />} />
            <Route path="buses" element={<Buses />} />
            <Route path="devices" element={<Devices />} />
            <Route path="routes" element={<RoutesPage />} />
            <Route path="stops" element={<Stops />} />
            <Route path="trips" element={<Trips />} />
            <Route path="conductors" element={<Conductors />} />
            <Route path="fares" element={<Fares />} />
            <Route path="tickets" element={<Tickets />} />
            <Route path="payments" element={<Payments />} />
            <Route path="tracking" element={<LiveTracking />} />
            <Route path="reports" element={<Reports />} />
          </Route>

          {/* Catch-all */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
};

export default App;
