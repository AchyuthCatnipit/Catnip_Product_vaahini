import { useState } from "react";
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  IconButton,
  InputAdornment,
  Stack,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import Visibility from "@mui/icons-material/Visibility";
import VisibilityOff from "@mui/icons-material/VisibilityOff";
import AutorenewIcon from "@mui/icons-material/Autorenew";
import CheckIcon from "@mui/icons-material/Check";
import CloseIcon from "@mui/icons-material/Close";
import LockResetIcon from "@mui/icons-material/LockReset";
import api, { errorText } from "../api";
import { SectionCard } from "../components/Section";
import PageHeader from "../components/PageHeader";

export const RULES = [
  [/.{10,}/, "At least 10 characters"],
  [/[A-Z]/, "An uppercase letter"],
  [/[a-z]/, "A lowercase letter"],
  [/\d/, "A number"],
  [/[^A-Za-z0-9]/, "A symbol (e.g. ! @ # $)"],
];
export const strong = (p) => RULES.every(([re]) => re.test(p));

const generate = () => {
  const sets = [
    "ABCDEFGHJKLMNPQRSTUVWXYZ",
    "abcdefghijkmnopqrstuvwxyz",
    "23456789",
    "!@#$%&*?",
  ];
  const rnd = (n) => crypto.getRandomValues(new Uint32Array(1))[0] % n;
  const pick = (s) => s[rnd(s.length)];
  const chars = sets.map(pick);
  while (chars.length < 14) chars.push(pick(sets.join("")));
  for (let i = chars.length - 1; i > 0; i--) {
    const j = rnd(i + 1);
    [chars[i], chars[j]] = [chars[j], chars[i]];
  }
  return chars.join("");
};

export function SecretField({
  label,
  value,
  onChange,
  autoComplete,
  extra,
  error,
  helperText,
}) {
  const [show, setShow] = useState(false);
  return (
    <TextField
      fullWidth
      label={label}
      value={value}
      type={show ? "text" : "password"}
      autoComplete={autoComplete}
      onChange={(e) => onChange(e.target.value)}
      error={error}
      helperText={helperText}
      slotProps={{
        input: {
          endAdornment: (
            <InputAdornment position="end">
              {extra}
              <Tooltip title={show ? "Hide" : "Show"}>
                <IconButton onClick={() => setShow(!show)} edge="end">
                  {show ? <VisibilityOff /> : <Visibility />}
                </IconButton>
              </Tooltip>
            </InputAdornment>
          ),
        },
      }}
    />
  );
}

export default function ChangePasswordPage() {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);

  const match = confirm.length > 0 && next === confirm;
  const canSave = current && strong(next) && match && !busy;

  const submit = async () => {
    setBusy(true);
    setMsg(null);
    try {
      await api.post("/profile/password", {
        current_password: current,
        new_password: next,
      });
      setMsg({
        type: "success",
        text: "Password changed. Use the new password the next time you log in.",
      });
      setCurrent("");
      setNext("");
      setConfirm("");
    } catch (e) {
      setMsg({ type: "error", text: errorText(e) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Stack spacing={2} sx={{ maxWidth: 640 }}>
      <PageHeader
        title="Change Password"
        subtitle="Choose a strong password you do not use anywhere else"
      />

      <SectionCard title="New Password">
        <Stack spacing={2.5} sx={{ p: 1 }}>
          <SecretField
            label="Current password"
            value={current}
            onChange={setCurrent}
            autoComplete="current-password"
          />

          <Box>
            <SecretField
              label="New password"
              value={next}
              onChange={setNext}
              autoComplete="new-password"
              extra={
                <Tooltip title="Generate a strong password">
                  <IconButton
                    onClick={() => {
                      const p = generate();
                      setNext(p);
                      setConfirm(p);
                    }}
                  >
                    <AutorenewIcon />
                  </IconButton>
                </Tooltip>
              }
            />
            <Stack direction="row" sx={{ flexWrap: "wrap", gap: 0.5, mt: 1 }}>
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
          </Box>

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

          {msg && (
            <Alert severity={msg.type} onClose={() => setMsg(null)}>
              {msg.text}
            </Alert>
          )}

          <Box sx={{ display: "flex", justifyContent: "flex-end", gap: 1 }}>
            <Button
              disabled={busy}
              onClick={() => {
                setCurrent("");
                setNext("");
                setConfirm("");
                setMsg(null);
              }}
            >
              Clear
            </Button>
            <Button
              variant="contained"
              disabled={!canSave}
              onClick={submit}
              startIcon={
                busy ? <CircularProgress size={16} /> : <LockResetIcon />
              }
            >
              Change password
            </Button>
          </Box>
        </Stack>
      </SectionCard>
    </Stack>
  );
}
