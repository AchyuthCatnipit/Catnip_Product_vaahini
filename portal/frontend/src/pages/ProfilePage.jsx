import { useEffect, useRef, useState } from "react";
import {
  Alert,
  Avatar,
  Box,
  Button,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  InputAdornment,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import PhotoCameraIcon from "@mui/icons-material/PhotoCamera";
import DeleteIcon from "@mui/icons-material/Delete";
import EditIcon from "@mui/icons-material/Edit";
import Visibility from "@mui/icons-material/Visibility";
import VisibilityOff from "@mui/icons-material/VisibilityOff";
import api, { errorText } from "../api";
import { SANMAR } from "../theme";
import { SectionCard } from "../components/Section";
import { dt } from "../utils/format";
import PageHeader from "../components/PageHeader";

const initials = (name = "") =>
  name
    .split(/\s+|_/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join("") || "?";
const announce = () =>
  window.dispatchEvent(new Event("vaahini:profile-updated"));

function Info({ label, value }) {
  return (
    <Box>
      <Typography variant="body2" color="text.secondary">
        {label}
      </Typography>
      <Typography fontWeight={600}>{value || "-"}</Typography>
    </Box>
  );
}

export default function ProfilePage() {
  const [me, setMe] = useState(null);
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [msg, setMsg] = useState(null);
  const [busy, setBusy] = useState("");
  const [emailOpen, setEmailOpen] = useState(false);
  const [newEmail, setNewEmail] = useState("");
  const [pw, setPw] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [emailErr, setEmailErr] = useState("");
  const fileRef = useRef(null);

  const apply = (data) => {
    setMe(data);
    setName(data.full_name);
    setPhone(data.phone || "");
  };

  useEffect(() => {
    api
      .get("/profile")
      .then((r) => apply(r.data))
      .catch((e) => setMsg({ type: "error", text: errorText(e) }));
  }, []);

  const run = async (key, fn, ok) => {
    setBusy(key);
    setMsg(null);
    try {
      const r = await fn();
      apply(r.data);
      announce();
      setMsg({ type: "success", text: ok });
      return true;
    } catch (e) {
      setMsg({ type: "error", text: errorText(e) });
      return false;
    } finally {
      setBusy("");
    }
  };

  const saveDetails = () =>
    run(
      "save",
      () => api.put("/profile", { full_name: name, phone }),
      "Profile saved",
    );

  const uploadPhoto = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (file.size > 2 * 1024 * 1024) {
      setMsg({ type: "error", text: "Photo is larger than 2 MB" });
      return;
    }
    const form = new FormData();
    form.append("file", file);
    await run(
      "photo",
      () => api.post("/profile/avatar", form),
      "Photo updated",
    );
  };

  const removePhoto = () =>
    run("photo", () => api.delete("/profile/avatar"), "Photo removed");

  const changeEmail = async () => {
    setBusy("email");
    setEmailErr("");
    try {
      const r = await api.post("/profile/email", {
        new_email: newEmail,
        current_password: pw,
      });
      apply(r.data);
      announce();
      setEmailOpen(false);
      setMsg({
        type: "success",
        text: `Email changed - from now on log in with ${r.data.email}`,
      });
    } catch (e) {
      setEmailErr(errorText(e));
    } finally {
      setBusy("");
    }
  };

  const dirty =
    me && (name.trim() !== me.full_name || phone.trim() !== (me.phone || ""));

  return (
    <Stack spacing={2} sx={{ maxWidth: 950 }}>
      <PageHeader
        title="My Profile"
        subtitle="Your photo, name and contact details"
      />
      {msg && (
        <Alert severity={msg.type} onClose={() => setMsg(null)}>
          {msg.text}
        </Alert>
      )}

      {me && (
        <SectionCard title="Profile">
          <Box
            sx={{
              display: "grid",
              gap: 4,
              gridTemplateColumns: { xs: "1fr", md: "220px 1fr" },
              alignItems: "start",
            }}
          >
            <Stack spacing={1.5} sx={{ alignItems: "center" }}>
              <Avatar
                src={me.avatar_url || undefined}
                sx={{
                  width: 160,
                  height: 160,
                  fontSize: 56,
                  fontWeight: 800,
                  bgcolor: SANMAR.lime,
                  color: "#111",
                  border: `3px solid ${SANMAR.green}`,
                }}
              >
                {initials(me.full_name)}
              </Avatar>
              <input
                ref={fileRef}
                type="file"
                hidden
                accept="image/png,image/jpeg,image/webp"
                onChange={uploadPhoto}
              />
              <Button
                size="small"
                variant="contained"
                onClick={() => fileRef.current?.click()}
                disabled={!!busy}
                startIcon={
                  busy === "photo" ? (
                    <CircularProgress size={14} />
                  ) : (
                    <PhotoCameraIcon />
                  )
                }
              >
                {me.avatar_url ? "Change photo" : "Upload photo"}
              </Button>
              {me.avatar_url && (
                <Button
                  size="small"
                  color="error"
                  onClick={removePhoto}
                  disabled={!!busy}
                  startIcon={<DeleteIcon />}
                >
                  Remove
                </Button>
              )}
              <Typography variant="caption" color="text.secondary">
                JPG, PNG or WEBP · max 2 MB
              </Typography>
            </Stack>

            <Stack spacing={2.5}>
              <TextField
                label="Full name"
                value={name}
                onChange={(e) => setName(e.target.value)}
              />
              <TextField
                label="Phone"
                value={phone}
                placeholder="+91 98765 43210"
                onChange={(e) => setPhone(e.target.value)}
              />
              <Box sx={{ display: "flex", gap: 1, alignItems: "center" }}>
                <TextField
                  label="Email (login)"
                  value={me.email}
                  fullWidth
                  slotProps={{ input: { readOnly: true } }}
                />
                <Button
                  variant="outlined"
                  startIcon={<EditIcon />}
                  sx={{ whiteSpace: "nowrap", height: 56 }}
                  onClick={() => {
                    setNewEmail("");
                    setPw("");
                    setEmailErr("");
                    setEmailOpen(true);
                  }}
                >
                  Change email
                </Button>
              </Box>
              <Box
                sx={{
                  display: "grid",
                  gap: 2,
                  gridTemplateColumns: { xs: "1fr", sm: "repeat(3, 1fr)" },
                }}
              >
                <Box>
                  <Typography variant="body2" color="text.secondary">
                    Role
                  </Typography>
                  <Chip
                    size="small"
                    color="primary"
                    variant="outlined"
                    label={me.role_label}
                    sx={{ mt: 0.5 }}
                  />
                </Box>
                <Info label="Account created" value={dt(me.created_at)} />
                <Info
                  label="Last login"
                  value={me.last_login ? dt(me.last_login) : "-"}
                />
              </Box>
              <Box sx={{ display: "flex", justifyContent: "flex-end", gap: 1 }}>
                <Button
                  disabled={!dirty || !!busy}
                  onClick={() => {
                    setName(me.full_name);
                    setPhone(me.phone || "");
                  }}
                >
                  Cancel
                </Button>
                <Button
                  variant="contained"
                  disabled={!dirty || !!busy}
                  onClick={saveDetails}
                  startIcon={
                    busy === "save" ? <CircularProgress size={14} /> : null
                  }
                >
                  Save changes
                </Button>
              </Box>
            </Stack>
          </Box>
        </SectionCard>
      )}

      <Dialog
        open={emailOpen}
        onClose={() => busy !== "email" && setEmailOpen(false)}
        fullWidth
        maxWidth="xs"
        PaperProps={{
          sx: {
            border: `1px solid ${SANMAR.green}`,
            bgcolor: "background.default",
          },
        }}
      >
        <DialogTitle>Change email (login)</DialogTitle>
        <DialogContent dividers>
          <Stack spacing={2} sx={{ pt: 1 }}>
            <Typography variant="body2" color="text.secondary">
              After this change you log in with the new email. Your password
              stays the same.
            </Typography>
            <TextField
              label="New email"
              type="email"
              value={newEmail}
              autoComplete="off"
              onChange={(e) => setNewEmail(e.target.value)}
            />
            <TextField
              label="Current password"
              type={showPw ? "text" : "password"}
              value={pw}
              autoComplete="current-password"
              onChange={(e) => setPw(e.target.value)}
              slotProps={{
                input: {
                  endAdornment: (
                    <InputAdornment position="end">
                      <IconButton onClick={() => setShowPw(!showPw)} edge="end">
                        {showPw ? <VisibilityOff /> : <Visibility />}
                      </IconButton>
                    </InputAdornment>
                  ),
                },
              }}
            />
            {emailErr && <Alert severity="error">{emailErr}</Alert>}
          </Stack>
        </DialogContent>
        <DialogActions sx={{ px: 3, py: 2 }}>
          <Button
            onClick={() => setEmailOpen(false)}
            disabled={busy === "email"}
          >
            Cancel
          </Button>
          <Button
            variant="contained"
            onClick={changeEmail}
            disabled={!newEmail || !pw || busy === "email"}
          >
            Change email
          </Button>
        </DialogActions>
      </Dialog>
    </Stack>
  );
}
