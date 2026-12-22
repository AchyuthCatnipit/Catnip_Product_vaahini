import { useEffect, useRef, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import CloudUploadIcon from "@mui/icons-material/CloudUpload";
import CloseIcon from "@mui/icons-material/Close";
import DescriptionIcon from "@mui/icons-material/Description";
import ImageIcon from "@mui/icons-material/Image";
import api, { errorText } from "../api";
import { dt } from "../utils/format";

const OK_TYPES = ["application/pdf", "image/jpeg", "image/png"];
const MAX = 10 * 1024 * 1024;
const size = (b) =>
  b > 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${Math.ceil(b / 1024)} KB`;
const tone = (s) =>
  /received/i.test(s)
    ? "success"
    : /reject|duplicate/i.test(s)
      ? "error"
      : /warehouse/i.test(s)
        ? "warning"
        : "default";

export function UploadChallanButton(props) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button
        variant="contained"
        startIcon={<CloudUploadIcon />}
        onClick={() => setOpen(true)}
        {...props}
      >
        Upload challan
      </Button>
      <ChallanUploadDialog open={open} onClose={() => setOpen(false)} />
    </>
  );
}

export default function ChallanUploadDialog({ open, onClose }) {
  const inputRef = useRef(null);
  const [files, setFiles] = useState([]);
  const [note, setNote] = useState("");
  const [drag, setDrag] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState(null);
  const [recent, setRecent] = useState([]);

  const loadRecent = () =>
    api
      .get("/challans/uploads")
      .then((r) => setRecent(r.data))
      .catch(() => {});
  useEffect(() => {
    if (!open) return undefined;
    loadRecent();
    const t = setInterval(loadRecent, 10000);
    return () => clearInterval(t);
  }, [open]);

  const add = (list) => {
    const next = [...files];
    const bad = [];
    for (const f of list) {
      if (!OK_TYPES.includes(f.type))
        bad.push(`${f.name}: only PDF, JPG or PNG`);
      else if (f.size > MAX) bad.push(`${f.name}: larger than 10 MB`);
      else if (!next.some((x) => x.name === f.name && x.size === f.size))
        next.push(f);
    }
    setFiles(next.slice(0, 5));
    setMsg(bad.length ? { type: "warning", text: bad.join(" · ") } : null);
  };

  const send = async () => {
    setBusy(true);
    setMsg(null);
    try {
      const form = new FormData();
      files.forEach((f) => form.append("files", f));
      form.append("note", note);
      const { data } = await api.post("/challans/upload", form);
      const parts = [];
      if (data.saved.length) {
        parts.push(
          `${data.saved.length} challan(s) uploaded. ` +
            (data.queued
              ? "A warehouse confirmation is already waiting - these will be checked right after it."
              : "The AI is reading them now - the warehouse pop-up appears in about a minute."),
        );
      }
      if (data.rejected.length)
        parts.push(
          "Not uploaded: " +
            data.rejected.map((r) => `${r.name} (${r.reason})`).join(" · "),
        );
      setMsg({
        type: data.saved.length
          ? data.rejected.length
            ? "warning"
            : "success"
          : "error",
        text: parts.join(" "),
      });
      setFiles([]);
      setNote("");
      loadRecent();
    } catch (e) {
      setMsg({ type: "error", text: errorText(e) });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog
      open={open}
      onClose={busy ? undefined : onClose}
      fullWidth
      maxWidth="sm"
    >
      <DialogTitle sx={{ display: "flex", alignItems: "center" }}>
        <Typography variant="h6" sx={{ flexGrow: 1, fontWeight: 700 }}>
          Upload Delivery Challan
        </Typography>
        <IconButton onClick={onClose} disabled={busy}>
          <CloseIcon />
        </IconButton>
      </DialogTitle>
      <DialogContent dividers>
        <Stack spacing={2}>
          <Typography color="text.secondary">
            For walk-in deliveries or paper challans: upload a PDF or a clear
            photo. The AI reads it, matches the PO and checks quantities - then
            you confirm in the warehouse pop-up.
          </Typography>

          <Box
            onClick={() => inputRef.current?.click()}
            onDragOver={(e) => {
              e.preventDefault();
              setDrag(true);
            }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDrag(false);
              add(e.dataTransfer.files);
            }}
            sx={{
              border: "2px dashed",
              borderColor: drag ? "primary.main" : "divider",
              borderRadius: 2,
              p: 4,
              textAlign: "center",
              cursor: "pointer",
              bgcolor: drag ? "rgba(95,211,74,0.08)" : "transparent",
            }}
          >
            <CloudUploadIcon sx={{ fontSize: 48, color: "primary.main" }} />
            <Typography sx={{ fontWeight: 700 }}>
              Drag files here or click to choose
            </Typography>
            <Typography variant="body2" color="text.secondary">
              PDF, JPG or PNG · up to 5 files · 10 MB each
            </Typography>
            <input
              ref={inputRef}
              hidden
              type="file"
              multiple
              accept="application/pdf,image/jpeg,image/png"
              onChange={(e) => {
                add(e.target.files);
                e.target.value = "";
              }}
            />
          </Box>

          {files.length > 0 && (
            <Stack spacing={1}>
              {files.map((f) => (
                <Box
                  key={f.name + f.size}
                  sx={{
                    display: "flex",
                    alignItems: "center",
                    gap: 1,
                    p: 1,
                    border: 1,
                    borderColor: "divider",
                    borderRadius: 1,
                  }}
                >
                  {f.type === "application/pdf" ? (
                    <DescriptionIcon color="primary" />
                  ) : (
                    <ImageIcon color="primary" />
                  )}
                  <Typography
                    sx={{
                      flexGrow: 1,
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      whiteSpace: "nowrap",
                    }}
                  >
                    {f.name}
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    {size(f.size)}
                  </Typography>
                  <IconButton
                    size="small"
                    onClick={() => setFiles(files.filter((x) => x !== f))}
                  >
                    <CloseIcon fontSize="small" />
                  </IconButton>
                </Box>
              ))}
              <TextField
                label="Note (optional)"
                placeholder="e.g. Walk-in delivery, driver Ramesh"
                value={note}
                onChange={(e) => setNote(e.target.value)}
                slotProps={{ htmlInput: { maxLength: 200 } }}
              />
            </Stack>
          )}

          {msg && <Alert severity={msg.type}>{msg.text}</Alert>}

          {recent.length > 0 && (
            <Box>
              <Typography sx={{ fontWeight: 700, mb: 1 }}>
                Recent uploads
              </Typography>
              <Stack spacing={0.75}>
                {recent.slice(0, 8).map((r) => (
                  <Box
                    key={r.file}
                    sx={{
                      display: "flex",
                      alignItems: "center",
                      gap: 1,
                      flexWrap: "wrap",
                    }}
                  >
                    <Typography
                      variant="body2"
                      sx={{ flexGrow: 1, minWidth: 160 }}
                    >
                      {r.original}{" "}
                      <Typography
                        component="span"
                        variant="caption"
                        color="text.secondary"
                      >
                        · {dt(r.at)} · {r.by}
                      </Typography>
                    </Typography>
                    <Chip
                      size="small"
                      variant="outlined"
                      color={tone(r.status)}
                      label={r.status}
                    />
                  </Box>
                ))}
              </Stack>
            </Box>
          )}
        </Stack>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose} disabled={busy}>
          Close
        </Button>
        <Button
          variant="contained"
          disabled={!files.length || busy}
          onClick={send}
          startIcon={
            busy ? <CircularProgress size={16} /> : <CloudUploadIcon />
          }
        >
          Upload {files.length || ""} file{files.length === 1 ? "" : "s"}
        </Button>
      </DialogActions>
    </Dialog>
  );
}
