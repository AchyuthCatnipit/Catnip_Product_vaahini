import { useEffect, useRef, useState } from "react";
import {
  Alert,
  AlertTitle,
  Badge,
  Box,
  Button,
  Card,
  Chip,
  Dialog,
  DialogContent,
  DialogTitle,
  IconButton,
  Snackbar,
  Stack,
  Tooltip,
  Typography,
} from "@mui/material";
import CampaignIcon from "@mui/icons-material/Campaign";
import CloseIcon from "@mui/icons-material/Close";
import api from "../api";
import { SANMAR } from "../theme";

const COLOR = {
  success: "#5FD34A",
  info: "#29B6F6",
  warning: "#FFA726",
  error: "#F44336",
};
const when = (s) =>
  new Date(s).toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
const firstLine = (m) => (m || "").split("\n").find((x) => x.length > 3) || "";

export default function NotificationBell() {
  const [items, setItems] = useState([]);
  const [unread, setUnread] = useState(0);
  const [open, setOpen] = useState(false);
  const [toast, setToast] = useState(null);
  const lastId = useRef(null);

  const load = async () => {
    try {
      const r = await api.get("/notifications");
      const list = r.data.items;
      setItems(list);
      setUnread(r.data.unread);
      const maxId = list.reduce((m, x) => Math.max(m, x.id), 0);
      if (lastId.current !== null) {
        const fresh = list.filter((x) => x.id > lastId.current && !x.read);
        if (fresh.length) setToast({ ...fresh[0], more: fresh.length - 1 });
      }
      lastId.current = Math.max(lastId.current ?? 0, maxId);
    } catch {
      /* backend restarting - try again next round */
    }
  };

  useEffect(() => {
    load();
    const t = setInterval(load, 20000);
    return () => clearInterval(t);
  }, []);

  const readOne = async (n) => {
    if (n.read) return;
    await api.post(`/notifications/${n.id}/read`);
    load();
  };
  const readAll = async () => {
    await api.post("/notifications/read-all");
    load();
  };

  return (
    <>
      <Tooltip
        title={unread ? `${unread} new notification(s)` : "Notifications"}
      >
        <IconButton onClick={() => setOpen(true)} sx={{ mr: 1 }}>
          <Badge badgeContent={unread} color="error" max={99}>
            <CampaignIcon
              sx={{
                color: unread ? SANMAR.lime : "text.secondary",
                fontSize: 30,
              }}
            />
          </Badge>
        </IconButton>
      </Tooltip>

      <Dialog
        open={open}
        onClose={() => setOpen(false)}
        fullWidth
        maxWidth="sm"
        scroll="paper"
        PaperProps={{
          sx: {
            border: `1px solid ${SANMAR.green}`,
            bgcolor: "background.default",
            maxHeight: "85vh",
          },
        }}
      >
        <DialogTitle sx={{ display: "flex", alignItems: "center", gap: 1 }}>
          <Typography variant="h5" sx={{ flexGrow: 1 }}>
            Notifications
          </Typography>
          <Button size="small" onClick={readAll} disabled={!unread}>
            Mark all read
          </Button>
          <IconButton onClick={() => setOpen(false)}>
            <CloseIcon />
          </IconButton>
        </DialogTitle>
        <DialogContent dividers>
          <Stack spacing={1.5}>
            {items.length === 0 && (
              <Typography color="text.secondary">
                No notifications yet
              </Typography>
            )}
            {items.map((n) => (
              <Card
                key={n.id}
                onClick={() => readOne(n)}
                sx={{
                  p: 1.5,
                  flexShrink: 0,
                  overflow: "visible",
                  cursor: n.read ? "default" : "pointer",
                  borderLeft: `4px solid ${COLOR[n.level] || SANMAR.grey}`,
                  opacity: n.read ? 0.7 : 1,
                }}
              >
                <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
                  {!n.read && (
                    <Box
                      sx={{
                        width: 8,
                        height: 8,
                        borderRadius: "50%",
                        bgcolor: SANMAR.lime,
                        flexShrink: 0,
                      }}
                    />
                  )}
                  <Typography
                    fontWeight={700}
                    sx={{ flexGrow: 1, color: COLOR[n.level] }}
                  >
                    {n.title}
                  </Typography>
                  <Typography
                    variant="body2"
                    color="text.secondary"
                    sx={{ whiteSpace: "nowrap" }}
                  >
                    {when(n.at)}
                  </Typography>
                </Box>
                <Typography
                  variant="body2"
                  sx={{ mt: 0.5, whiteSpace: "pre-line" }}
                >
                  {(n.message || "").split("\n").slice(0, 4).join("\n")}
                </Typography>
                {n.documents && (
                  <Stack
                    direction="row"
                    sx={{ mt: 1, flexWrap: "wrap", gap: 0.5 }}
                  >
                    {n.documents.split(", ").map((doc) => (
                      <Chip
                        key={doc}
                        size="small"
                        variant="outlined"
                        label={doc}
                      />
                    ))}
                  </Stack>
                )}
              </Card>
            ))}
          </Stack>
        </DialogContent>
      </Dialog>

      <Snackbar
        open={!!toast}
        autoHideDuration={8000}
        onClose={() => setToast(null)}
        anchorOrigin={{ vertical: "top", horizontal: "right" }}
        sx={{ mt: 9 }}
      >
        {toast ? (
          <Alert
            severity={toast.level}
            variant="filled"
            onClose={() => setToast(null)}
            onClick={() => {
              setOpen(true);
              setToast(null);
            }}
            sx={{ cursor: "pointer", maxWidth: 460 }}
          >
            <AlertTitle sx={{ fontWeight: 700 }}>
              {toast.title}
              {toast.documents ? ` · ${toast.documents}` : ""}
            </AlertTitle>
            {firstLine(toast.message)}
            {toast.more > 0 && (
              <Box sx={{ mt: 0.5, fontWeight: 700 }}>
                + {toast.more} more - click to see all
              </Box>
            )}
          </Alert>
        ) : (
          <span />
        )}
      </Snackbar>
    </>
  );
}
