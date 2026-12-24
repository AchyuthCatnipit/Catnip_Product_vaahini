import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  CircularProgress,
  IconButton,
  InputAdornment,
  TextField,
  Typography,
} from "@mui/material";
import Visibility from "@mui/icons-material/Visibility";
import VisibilityOff from "@mui/icons-material/VisibilityOff";
import { useAuth } from "../auth/AuthContext";
import { errorText } from "../api";

export default function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [notice] = useState(() => {
    try {
      const m = sessionStorage.getItem("vaahini.logoutReason");
      sessionStorage.removeItem("vaahini.logoutReason");
      return m || "";
    } catch {
      return "";
    }
  });
  const [busy, setBusy] = useState(false);
  const [showPw, setShowPw] = useState(false);
  const [unlocked, setUnlocked] = useState(false);

  if (user) return <Navigate to="/" replace />;

  const submit = async (e) => {
    e.preventDefault();
    if (!email || !password) {
      setError("Enter your email and password");
      return;
    }
    setBusy(true);
    setError("");
    try {
      await login(email, password);
      navigate("/dashboard");
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Box
      sx={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        bgcolor: "#1C1C1C",
      }}
    >
      <Card sx={{ width: 380 }} elevation={3}>
        <CardContent component="form" onSubmit={submit} sx={{ p: 4 }}>
          <Box
            sx={{
              width: 48,
              height: 4,
              bgcolor: "primary.main",
              borderRadius: 2,
              mb: 1.5,
            }}
          />
          <Typography variant="h5" fontWeight={700}>
            VAAHINI ERP
          </Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 3 }}>
            Procurement &amp; Inventory Automation
          </Typography>
          {notice && (
            <Alert severity="info" sx={{ mb: 2 }}>
              {notice}
            </Alert>
          )}
          {error && (
            <Alert severity="error" sx={{ mb: 2 }}>
              {error}
            </Alert>
          )}

          <TextField
            label="Email"
            type="email"
            fullWidth
            margin="normal"
            autoComplete="username"
            onMouseDown={() => setUnlocked(true)}
            onFocus={() => setUnlocked(true)}
            slotProps={{ input: { readOnly: !unlocked } }}
            value={email}
            onChange={(e) => {
              setEmail(e.target.value);
              setError("");
            }}
          />

          <TextField
            fullWidth
            margin="normal"
            label="Password"
            type={showPw ? "text" : "password"}
            autoComplete="current-password"
            onMouseDown={() => setUnlocked(true)}
            onFocus={() => setUnlocked(true)}
            value={password}
            onChange={(e) => {
              setPassword(e.target.value);
              setError("");
            }}
            slotProps={{
              input: {
                readOnly: !unlocked,
                endAdornment: (
                  <InputAdornment position="end">
                    <IconButton
                      onClick={() => setShowPw(!showPw)}
                      edge="end"
                      aria-label="show password"
                      sx={{ color: "text.secondary" }}
                    >
                      {showPw ? <VisibilityOff /> : <Visibility />}
                    </IconButton>
                  </InputAdornment>
                ),
              },
            }}
          />

          <Box sx={{ textAlign: "right", mt: 0.5 }}>
            <Button
              type="button"
              size="small"
              onClick={() => navigate("/forgot-password")}
              sx={{ textTransform: "none", fontWeight: 600 }}
            >
              Forgot password?
            </Button>
          </Box>

          <Button
            type="submit"
            variant="contained"
            fullWidth
            size="large"
            sx={{ mt: 2 }}
            disabled={busy}
          >
            {busy ? <CircularProgress size={24} color="inherit" /> : "Log in"}
          </Button>
        </CardContent>
      </Card>
    </Box>
  );
}
