import { Navigate, Route, Routes, useNavigate } from "react-router-dom";
import {
  Box,
  Button,
  CircularProgress,
  Stack,
  Typography,
} from "@mui/material";
import LockIcon from "@mui/icons-material/Lock";
import { useAuth } from "./auth/AuthContext";
import { can, homeFor } from "./auth/permissions";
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
import PoMatchPage from "./pages/PoMatchPage";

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

function NoAccess() {
  const { user } = useAuth();
  const navigate = useNavigate();
  return (
    <Stack
      spacing={2}
      sx={{ alignItems: "center", textAlign: "center", mt: 10 }}
    >
      <LockIcon sx={{ fontSize: 56, color: "text.secondary" }} />
      <Typography variant="h5" sx={{ fontWeight: 700 }}>
        No access
      </Typography>
      <Typography color="text.secondary">
        Your role does not include this page. Ask a Super Admin if you need it.
      </Typography>
      <Button
        variant="contained"
        onClick={() => navigate(homeFor(user), { replace: true })}
      >
        Go to my start page
      </Button>
    </Stack>
  );
}

// Show the page only if the user's role has the permission
function Need({ perm, children }) {
  const { user } = useAuth();
  return can(user, perm) ? children : <NoAccess />;
}

function Home() {
  const { user } = useAuth();
  return <Navigate to={homeFor(user)} replace />;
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
        <Route index element={<Home />} />
        <Route
          path="dashboard"
          element={
            <Need perm="dashboard.view">
              <DashboardPage />
            </Need>
          }
        />
        <Route
          path="purchase"
          element={
            <Need perm="purchase.view">
              <PurchasePage />
            </Need>
          }
        />
        <Route
          path="purchase/order/:id"
          element={
            <Need perm="purchase.view">
              <PurchaseOrderPage />
            </Need>
          }
        />
        <Route
          path="purchase/vendor-ranking"
          element={
            <Need perm="purchase.view">
              <VendorRankingPage />
            </Need>
          }
        />
        <Route
          path="purchase/vendor/:id"
          element={
            <Need perm="purchase.view">
              <VendorPage />
            </Need>
          }
        />
        <Route
          path="purchase/new-request"
          element={
            <Need perm="requests.create">
              <NewRequestPage />
            </Need>
          }
        />
        <Route
          path="inventory"
          element={
            <Need perm="inventory.view">
              <InventoryPage />
            </Need>
          }
        />
        <Route
          path="inventory/receipt/:id"
          element={
            <Need perm="inventory.view">
              <ReceiptPage />
            </Need>
          }
        />
        <Route
          path="inventory/product/:id"
          element={
            <Need perm="inventory.view">
              <ProductPage />
            </Need>
          }
        />
        <Route
          path="activity"
          element={
            <Need perm="activity.view">
              <ActivityPage />
            </Need>
          }
        />
        <Route
          path="reports"
          element={
            <Need perm="reports.view">
              <ReportsPage />
            </Need>
          }
        />
        <Route
          path="approvals-history"
          element={
            <Need perm="approvals.history">
              <ApprovalsHistoryPage />
            </Need>
          }
        />
        <Route
          path="purchase/match"
          element={
            <Need perm="purchase.view">
              <PoMatchPage />
            </Need>
          }
        />
        <Route
          path="triggers"
          element={
            <Need perm="admin">
              <TriggersPage />
            </Need>
          }
        />
        <Route
          path="users"
          element={
            <Need perm="admin">
              <UsersPage />
            </Need>
          }
        />
        <Route
          path="audit"
          element={
            <Need perm="admin">
              <AuditPage />
            </Need>
          }
        />
        <Route path="profile" element={<ProfilePage />} />
        <Route path="change-password" element={<ChangePasswordPage />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
