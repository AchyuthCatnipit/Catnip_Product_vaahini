import { useEffect, useState } from "react";
import {
  Link as RouterLink,
  useNavigate,
  useSearchParams,
} from "react-router-dom";
import {
  Alert,
  Button,
  Chip,
  CircularProgress,
  Link,
  Stack,
  Typography,
} from "@mui/material";
import CheckIcon from "@mui/icons-material/Check";
import CloseIcon from "@mui/icons-material/Close";
import api, { errorText } from "../api";
import AuthShell from "../components/AuthShell";
import { RULES, SecretField, strong } from "./ChangePasswordPage";

export default function ResetPasswordPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const token = params.get("token") || "";
  const [check, setCheck] = useState(null);
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  useEffect(() => {
    api
      .get("/password-reset/verify", { params: { token } })
      .then((r) => setCheck(r.data))
      .catch(() => setCheck({ valid: false }));
  }, [token]);

  const match = confirm.length > 0 && next === confirm;

  const submit = async () => {
    setBusy(true);
    setError("");
    try {
      await api.post("/password-reset/confirm", { token, new_password: next });
      setDone(true);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  if (!check) {
    return (
      <AuthShell title="Reset password">
        <CircularProgress />
      </AuthShell>
    );
  }

  if (!check.valid) {
    return (
      <AuthShell
        title="Link expired"
        subtitle="This reset link is invalid, already used or older than 15 minutes"
      >
        <Stack spacing={2}>
          <Button
            variant="contained"
            size="large"
            onClick={() => navigate("/forgot-password")}
          >
            Request a new link
          </Button>
          <Link
            component={RouterLink}
            to="/login"
            underline="hover"
            sx={{ textAlign: "center" }}
          >
            ← Back to login
          </Link>
        </Stack>
      </AuthShell>
    );
  }

  if (done) {
    return (
      <AuthShell
        title="Password changed"
        subtitle="You can now log in with your new password"
      >
        <Button
          variant="contained"
          size="large"
          fullWidth
          onClick={() => navigate("/login")}
        >
          Go to login
        </Button>
      </AuthShell>
    );
  }

  return (
    <AuthShell
      title="Reset password"
      subtitle={`Choose a new password for ${check.email}`}
    >
      <Stack spacing={2}>
        <SecretField
          label="New password"
          value={next}
          onChange={setNext}
          autoComplete="new-password"
        />
        <Stack direction="row" sx={{ flexWrap: "wrap", gap: 0.5 }}>
          {RULES.map(([re, label]) => {
            const ok = re.test(next);
            return (
              <Chip
                key={label}
                size="small"
                icon={ok ? <CheckIcon /> : <CloseIcon />}
                label={label}
                color={ok ? "success" : "default"}
                variant={ok ? "filled" : "outlined"}
              />
            );
          })}
        </Stack>
        <SecretField
          label="Confirm new password"
          value={confirm}
          onChange={setConfirm}
          autoComplete="new-password"
          error={confirm.length > 0 && !match}
          helperText={
            confirm.length === 0
              ? " "
              : match
                ? "✓ Passwords match"
                : "Passwords do not match"
          }
        />
        {error && <Alert severity="error">{error}</Alert>}
        <Button
          variant="contained"
          size="large"
          fullWidth
          disabled={!strong(next) || !match || busy}
          onClick={submit}
          startIcon={busy ? <CircularProgress size={18} /> : null}
        >
          Reset password
        </Button>
        <Typography
          variant="body2"
          color="text.secondary"
          sx={{ textAlign: "center" }}
        >
          This link works once and expires 15 minutes after it was sent.
        </Typography>
      </Stack>
    </AuthShell>
  );
}
