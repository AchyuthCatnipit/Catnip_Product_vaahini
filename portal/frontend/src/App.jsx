import { Navigate, Route, Routes } from "react-router-dom";
import { Box, CircularProgress } from "@mui/material";
import { useAuth } from "./auth/AuthContext";
import Layout from "./components/Layout";
import LoginPage from "./pages/LoginPage";
import DashboardPage from "./pages/DashboardPage";
import PurchasePage from "./pages/PurchasePage";
import InventoryPage from "./pages/InventoryPage";
import ActivityPage from "./pages/ActivityPage";
import TriggersPage from "./pages/TriggersPage";
import UsersPage from "./pages/UsersPage";
import AuditPage from "./pages/AuditPage";
import ProfilePage from "./pages/ProfilePage";
import ChangePasswordPage from "./pages/ChangePasswordPage";
import ForgotPasswordPage from "./pages/ForgotPasswordPage";
import ResetPasswordPage from "./pages/ResetPasswordPage";
import PurchaseOrderPage from "./pages/PurchaseOrderPage";
import ReceiptPage from "./pages/ReceiptPage";
import VendorPage from "./pages/VendorPage";
import ProductPage from "./pages/ProductPage";
import NewRequestPage from "./pages/NewRequestPage";
import ReportsPage from "./pages/ReportsPage";
import ApprovalsHistoryPage from "./pages/ApprovalsHistoryPage";
import VendorRankingPage from "./pages/VendorRankingPage";

function Protected({ children }) {
  const { user, ready } = useAuth();
  if (!ready) {
    return (
      <Box sx={{ display: "flex", justifyContent: "center", mt: 10 }}>
        <CircularProgress />
      </Box>
    );
  }
  return user ? children : <Navigate to="/login" replace />;
}

export default function App() {
  return (
    <Routes>
      {/* Public pages - no login needed */}
      <Route path="/login" element={<LoginPage />} />
      <Route path="/forgot-password" element={<ForgotPasswordPage />} />
      <Route path="/reset-password" element={<ResetPasswordPage />} />

      {/* Everything below needs a login */}
      <Route
        path="/"
        element={
          <Protected>
            <Layout />
          </Protected>
        }
      >
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<DashboardPage />} />
        <Route path="purchase" element={<PurchasePage />} />
        <Route path="purchase/order/:id" element={<PurchaseOrderPage />} />
        <Route path="purchase/vendor/:id" element={<VendorPage />} />
        <Route path="purchase/new-request" element={<NewRequestPage />} />
        <Route path="inventory" element={<InventoryPage />} />
        <Route path="inventory/receipt/:id" element={<ReceiptPage />} />
        <Route path="inventory/product/:id" element={<ProductPage />} />
        <Route path="activity" element={<ActivityPage />} />
        <Route path="reports" element={<ReportsPage />} />
        <Route path="triggers" element={<TriggersPage />} />
        <Route path="users" element={<UsersPage />} />
        <Route path="audit" element={<AuditPage />} />
        <Route path="profile" element={<ProfilePage />} />
        <Route path="change-password" element={<ChangePasswordPage />} />
        <Route path="approvals-history" element={<ApprovalsHistoryPage />} />
        <Route path="purchase/vendor-ranking" element={<VendorRankingPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
