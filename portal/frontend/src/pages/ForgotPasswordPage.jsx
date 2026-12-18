import { useState } from "react";
import { Link as RouterLink } from "react-router-dom";
import {
  Alert,
  Button,
  CircularProgress,
  Link,
  Stack,
  TextField,
} from "@mui/material";
import api, { errorText } from "../api";
import AuthShell from "../components/AuthShell";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState("");
  const [error, setError] = useState("");

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const r = await api.post("/password-reset/request", { email });
      setSent(r.data.message);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell
      title="Forgot password"
      subtitle="Enter your login email and we will send you a reset link"
    >
      <form onSubmit={submit}>
        <Stack spacing={2}>
          {sent ? (
            <Alert severity="success">{sent}</Alert>
          ) : (
            <>
              <TextField
                label="Email"
                type="email"
                fullWidth
                value={email}
                autoComplete="username"
                onChange={(e) => setEmail(e.target.value)}
              />
              {error && <Alert severity="error">{error}</Alert>}
              <Button
                type="submit"
                variant="contained"
                size="large"
                fullWidth
                disabled={!email || busy}
                startIcon={busy ? <CircularProgress size={18} /> : null}
              >
                Send reset link
              </Button>
            </>
          )}
          <Link
            component={RouterLink}
            to="/login"
            underline="hover"
            sx={{ textAlign: "center" }}
          >
            ← Back to login
          </Link>
        </Stack>
      </form>
    </AuthShell>
  );
}
