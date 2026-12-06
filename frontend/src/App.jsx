
import { Routes, Route, Navigate } from "react-router-dom";

import Home from "./pages/Home";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Dashboard from "./pages/Dashboard";
import Report from "./pages/Report";
import HealthcareAssistant from "./pages/HealthcareAssistant";
import PrescriptionExplanation from "./pages/PrescriptionExplanation";
import HealthcareFacilities from "./pages/HealthcareFacilities";

import AdminDashboard from "./pages/admin/AdminDashboard";
import KnowledgeManagement from "./pages/admin/KnowledgeManagement";
import ReportManagement from "./pages/admin/ReportManagement";
import FacilityManagement from "./pages/admin/FacilityManagement";
import EmergencyContactManagement from "./pages/admin/EmergencyContactManagement";

import ProtectedRoute from "./components/ProtectedRoute";
import AdminRoute from "./components/AdminRoute";
import DashboardLayout from "./components/DashboardLayout";

function App() {
  return (
    <Routes>
      {/* Public Pages */}
      <Route path="/" element={<Home />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register" element={<Register />} />

      {/* User Protected Pages */}
      <Route
        path="/dashboard"
        element={
          <ProtectedRoute>
            <DashboardLayout>
              <Dashboard />
            </DashboardLayout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/reports"
        element={
          <ProtectedRoute>
            <DashboardLayout>
              <Report />
            </DashboardLayout>
          </ProtectedRoute>
        }
      />

      <Route
        path="/assistant"
        element={
          <ProtectedRoute>
            <HealthcareAssistant />
          </ProtectedRoute>
        }
      />

      <Route
        path="/prescription"
        element={
          <ProtectedRoute>
            <PrescriptionExplanation />
          </ProtectedRoute>
        }
      />

      <Route
        path="/facilities"
        element={
          <ProtectedRoute>
            <HealthcareFacilities />
          </ProtectedRoute>
        }
      />

      {/* Admin Protected Pages */}
      <Route
        path="/admin"
        element={
          <AdminRoute>
            <AdminDashboard />
          </AdminRoute>
        }
      />

      <Route
        path="/admin/knowledge"
        element={
          <AdminRoute>
            <KnowledgeManagement />
          </AdminRoute>
        }
      />

      <Route
        path="/admin/facilities"
        element={
          <AdminRoute>
            <FacilityManagement />
          </AdminRoute>
        }
      />

      <Route
        path="/admin/emergency-contacts"
        element={
          <AdminRoute>
            <EmergencyContactManagement />
          </AdminRoute>
        }
      />

      <Route
        path="/admin/reports"
        element={
          <AdminRoute>
            <ReportManagement />
          </AdminRoute>
        }
      />

      {/* Unknown Route */}
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

export default App;
