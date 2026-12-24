import { useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Chip,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  FormControlLabel,
  IconButton,
  InputAdornment,
  MenuItem,
  Stack,
  Switch,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import PersonAddIcon from "@mui/icons-material/PersonAdd";
import EditIcon from "@mui/icons-material/Edit";
import KeyIcon from "@mui/icons-material/Key";
import LockOpenIcon from "@mui/icons-material/LockOpen";
import Visibility from "@mui/icons-material/Visibility";
import VisibilityOff from "@mui/icons-material/VisibilityOff";
import AutorenewIcon from "@mui/icons-material/Autorenew";
import CheckIcon from "@mui/icons-material/Check";
import CloseIcon from "@mui/icons-material/Close";
import DataGrid from "../components/AppGrid";
import api, { errorText } from "../api";
import { SANMAR } from "../theme";
import { useAuth } from "../auth/AuthContext";
import { dt } from "../utils/format";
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

export function PasswordField({ value, onChange, label = "Password" }) {
  const [show, setShow] = useState(false);
  return (
    <Box>
      <TextField
        fullWidth
        label={label}
        type={show ? "text" : "password"}
        value={value}
        autoComplete="new-password"
        onChange={(e) => onChange(e.target.value)}
        slotProps={{
          input: {
            endAdornment: (
              <InputAdornment position="end">
                <Tooltip title="Generate a strong password">
                  <IconButton
                    onClick={() => {
                      onChange(generate());
                      setShow(true);
                    }}
                  >
                    <AutorenewIcon />
                  </IconButton>
                </Tooltip>
                <IconButton onClick={() => setShow(!show)}>
                  {show ? <VisibilityOff /> : <Visibility />}
                </IconButton>
              </InputAdornment>
            ),
          },
        }}
      />
      <Stack direction="row" sx={{ flexWrap: "wrap", gap: 0.5, mt: 1 }}>
        {RULES.map(([re, text]) => {
          const ok = re.test(value);
          return (
            <Chip
              key={text}
              size="small"
              icon={ok ? <CheckIcon /> : <CloseIcon />}
              label={text}
              color={ok ? "success" : "default"}
              variant={ok ? "filled" : "outlined"}
            />
          );
        })}
      </Stack>
      {show && value && (
        <Typography variant="body2" sx={{ mt: 1, color: "warning.main" }}>
          Copy this password now and share it privately with the user - it is
          not shown again.
        </Typography>
      )}
    </Box>
  );
}

const paperSx = {
  border: `1px solid ${SANMAR.green}`,
  bgcolor: "background.default",
};

export default function UsersPage() {
  const { user: me } = useAuth();
  const [users, setUsers] = useState([]);
  const [roles, setRoles] = useState([]);
  const [locks, setLocks] = useState({}); // email -> minutes left
  const [limit, setLimit] = useState("");
  const [savedLimit, setSavedLimit] = useState(null);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");
  const [dialog, setDialog] = useState(null); // {mode: 'create'|'edit'|'password', user}
  const [form, setForm] = useState({});
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState("");

  const loadLocks = () =>
    api
      .get("/auth/locks")
      .then((r) => setLocks(r.data))
      .catch(() => {});

  const loadLimit = () =>
    api
      .get("/settings")
      .then((r) => {
        setLimit(String(r.data.po_approval_limit));
        setSavedLimit(r.data.po_approval_limit);
      })
      .catch(() => {});

  const load = async () => {
    try {
      const [u, r] = await Promise.all([
        api.get("/users"),
        api.get("/users/roles"),
      ]);
      setUsers(u.data);
      setRoles(r.data);
    } catch (e) {
      setError(errorText(e));
    }
    loadLocks();
    loadLimit();
  };

  useEffect(() => {
    load();
    const t = setInterval(loadLocks, 30000);
    return () => clearInterval(t);
  }, []);

  const saveLimit = async () => {
    try {
      const r = await api.put("/settings", {
        po_approval_limit: Number(limit),
      });
      setSavedLimit(r.data.po_approval_limit);
      setInfo(
        `PO approval limit set to Rs ${Number(r.data.po_approval_limit).toLocaleString("en-IN")}`,
      );
    } catch (e) {
      setError(errorText(e));
    }
  };

  const unlock = async (u) => {
    try {
      await api.post(`/auth/unlock/${u.id}`);
      setInfo(`${u.email} unlocked - they can log in again`);
      loadLocks();
    } catch (e) {
      setError(errorText(e));
    }
  };

  const open = (mode, user = null) => {
    setFormError("");
    setForm(
      mode === "create"
        ? { full_name: "", email: "", role: "purchase_executive", password: "" }
        : mode === "edit"
          ? {
              full_name: user.full_name,
              role: user.role,
              is_active: user.is_active,
            }
          : { password: "" },
    );
    setDialog({ mode, user });
  };

  const submit = async () => {
    setBusy(true);
    setFormError("");
    try {
      if (dialog.mode === "create") {
        await api.post("/users", form);
        setInfo(`User ${form.email} created`);
      } else if (dialog.mode === "edit") {
        await api.patch(`/users/${dialog.user.id}`, form);
        setInfo(`User ${dialog.user.email} updated`);
      } else {
        await api.post(`/users/${dialog.user.id}/password`, {
          password: form.password,
        });
        setInfo(`Password reset for ${dialog.user.email}`);
      }
      setDialog(null);
      load();
    } catch (e) {
      setFormError(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  const canSave =
    dialog?.mode === "create"
      ? form.full_name?.trim() &&
        form.email?.trim() &&
        strong(form.password || "")
      : dialog?.mode === "password"
        ? strong(form.password || "")
        : true;

  const columns = [
    { field: "full_name", headerName: "Name", flex: 1, minWidth: 180 },
    { field: "email", headerName: "Email", flex: 1.2, minWidth: 220 },
    {
      field: "role_label",
      headerName: "Role",
      width: 210,
      renderCell: (p) => (
        <Chip
          size="small"
          color="primary"
          variant="outlined"
          label={p.row.role_label}
        />
      ),
    },
    {
      field: "is_active",
      headerName: "Status",
      width: 110,
      renderCell: (p) => (
        <Chip
          size="small"
          label={p.row.is_active ? "Active" : "Disabled"}
          color={p.row.is_active ? "success" : "default"}
          variant={p.row.is_active ? "filled" : "outlined"}
        />
      ),
    },
    {
      field: "locked",
      headerName: "Lock",
      width: 180,
      sortable: false,
      disableExport: true,
      renderCell: (p) =>
        locks[p.row.email] ? (
          <Box
            sx={{
              display: "flex",
              gap: 1,
              alignItems: "center",
              height: "100%",
            }}
          >
            <Chip
              size="small"
              color="error"
              variant="outlined"
              label={`Locked ${locks[p.row.email]} min`}
            />
            <Tooltip title="Unlock now">
              <IconButton
                size="small"
                color="primary"
                onClick={(e) => {
                  e.stopPropagation();
                  unlock(p.row);
                }}
              >
                <LockOpenIcon fontSize="small" />
              </IconButton>
            </Tooltip>
          </Box>
        ) : (
          "-"
        ),
    },
    {
      field: "created_at",
      headerName: "Created",
      width: 165,
      renderCell: (p) => dt(p.row.created_at),
    },
    {
      field: "last_login",
      headerName: "Last Login",
      width: 165,
      renderCell: (p) => (p.row.last_login ? dt(p.row.last_login) : "Never"),
    },
    {
      field: "actions",
      headerName: "",
      width: 100,
      sortable: false,
      disableExport: true,
      renderCell: (p) => (
        <Box>
          <Tooltip title="Edit">
            <IconButton size="small" onClick={() => open("edit", p.row)}>
              <EditIcon fontSize="small" />
            </IconButton>
          </Tooltip>
          <Tooltip title="Reset password">
            <IconButton size="small" onClick={() => open("password", p.row)}>
              <KeyIcon fontSize="small" />
            </IconButton>
          </Tooltip>
        </Box>
      ),
    },
  ];

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Users"
        subtitle="Who can log in to the VAAHINI portal"
        onRefresh={load}
        actions={
          <Button
            variant="contained"
            startIcon={<PersonAddIcon />}
            onClick={() => open("create")}
          >
            Create user
          </Button>
        }
      />
      {error && (
        <Alert severity="error" onClose={() => setError("")}>
          {error}
        </Alert>
      )}
      {info && (
        <Alert severity="success" onClose={() => setInfo("")}>
          {info}
        </Alert>
      )}

      {/* Approval limit (two-level PO approval) */}
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 1.5,
          flexWrap: "wrap",
          px: 2,
          py: 1.25,
          border: `1px solid ${SANMAR.border}`,
          borderRadius: 2,
        }}
      >
        <Typography sx={{ fontWeight: 700 }}>PO approval limit</Typography>
        <TextField
          size="small"
          type="number"
          value={limit}
          onChange={(e) => setLimit(e.target.value)}
          sx={{ width: 170 }}
          slotProps={{
            input: {
              startAdornment: (
                <InputAdornment position="start">₹</InputAdornment>
              ),
            },
          }}
        />
        <Button
          variant="outlined"
          onClick={saveLimit}
          disabled={limit === "" || Number(limit) === savedLimit}
        >
          Save
        </Button>
        <Typography variant="body2" color="text.secondary">
          Up to this amount the Procurement Manager approves; above it,
          Management approves as well.
        </Typography>
      </Box>

      <Box sx={{ height: 520 }}>
        <DataGrid
          rows={users}
          columns={columns}
          showToolbar={false}
          disableRowSelectionOnClick
          getRowClassName={(p) => (p.row.is_active ? "" : "off")}
          sx={{ "& .off": { opacity: 0.55 } }}
        />
      </Box>

      <Dialog
        open={!!dialog}
        onClose={() => !busy && setDialog(null)}
        fullWidth
        maxWidth="sm"
        slotProps={{ paper: { sx: paperSx } }}
      >
        <DialogTitle>
          {dialog?.mode === "create"
            ? "Create user"
            : dialog?.mode === "edit"
              ? `Edit ${dialog.user.email}`
              : `Reset password - ${dialog?.user.email}`}
        </DialogTitle>
        <DialogContent dividers>
          <Stack spacing={2} sx={{ pt: 1 }}>
            {dialog?.mode !== "password" && (
              <TextField
                label="Full name"
                value={form.full_name || ""}
                onChange={(e) =>
                  setForm({ ...form, full_name: e.target.value })
                }
              />
            )}
            {dialog?.mode === "create" && (
              <TextField
                label="Email (login)"
                type="email"
                value={form.email || ""}
                autoComplete="off"
                onChange={(e) => setForm({ ...form, email: e.target.value })}
              />
            )}
            {dialog?.mode !== "password" && (
              <TextField
                select
                label="Role"
                value={form.role || ""}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
              >
                {roles.map((r) => (
                  <MenuItem key={r.value} value={r.value}>
                    {r.label}
                  </MenuItem>
                ))}
              </TextField>
            )}
            {dialog?.mode === "edit" && (
              <FormControlLabel
                label={
                  form.is_active
                    ? "Active - can log in"
                    : "Disabled - cannot log in"
                }
                control={
                  <Switch
                    checked={!!form.is_active}
                    disabled={dialog.user.email === me?.email}
                    onChange={(e) =>
                      setForm({ ...form, is_active: e.target.checked })
                    }
                  />
                }
              />
            )}
            {dialog?.mode !== "edit" && (
              <PasswordField
                value={form.password || ""}
                onChange={(v) => setForm({ ...form, password: v })}
                label={dialog?.mode === "create" ? "Password" : "New password"}
              />
            )}
            {formError && <Alert severity="error">{formError}</Alert>}
          </Stack>
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 2 }}>
          <Button onClick={() => setDialog(null)} disabled={busy}>
            Cancel
          </Button>
          <Button
            variant="contained"
            onClick={submit}
            disabled={busy || !canSave}
          >
            {dialog?.mode === "create"
              ? "Create"
              : dialog?.mode === "edit"
                ? "Save"
                : "Reset password"}
          </Button>
        </DialogActions>
      </Dialog>
    </Stack>
  );
}
