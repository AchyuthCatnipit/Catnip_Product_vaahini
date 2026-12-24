import { useEffect, useMemo, useRef, useState } from "react";
import {
  Alert,
  AlertTitle,
  Badge,
  Box,
  Button,
  Card,
  Chip,
  Collapse,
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
import ExpandMoreIcon from "@mui/icons-material/ExpandMore";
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

// Notifications about the same document(s) become one group, newest first
function groupItems(items) {
  const map = new Map();
  for (const n of items) {
    const key = n.documents ? `doc:${n.documents}` : `id:${n.id}`;
    if (!map.has(key)) map.set(key, { key, documents: n.documents, items: [] });
    map.get(key).items.push(n);
  }
  return [...map.values()].map((g) => ({
    ...g,
    latest: g.items[0],
    unread: g.items.filter((x) => !x.read).length,
  }));
}

function GroupCard({ group, expanded, onToggle }) {
  const n = group.latest;
  const many = group.items.length > 1;
  return (
    <Card
      onClick={onToggle}
      sx={{
        p: 1.5,
        flexShrink: 0,
        overflow: "visible",
        cursor: "pointer",
        borderLeft: `4px solid ${COLOR[n.level] || SANMAR.grey}`,
        opacity: group.unread ? 1 : 0.7,
      }}
    >
      <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
        {group.unread > 0 && (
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
          sx={{ flexGrow: 1, fontWeight: 700, color: COLOR[n.level] }}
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
      <Typography variant="body2" sx={{ mt: 0.5, whiteSpace: "pre-line" }}>
        {(n.message || "")
          .split("\n")
          .slice(0, many && !expanded ? 2 : 4)
          .join("\n")}
      </Typography>

      {(group.documents || many) && (
        <Stack
          direction="row"
          sx={{ mt: 1, flexWrap: "wrap", gap: 0.5, alignItems: "center" }}
        >
          {group.documents &&
            group.documents
              .split(", ")
              .map((doc) => (
                <Chip key={doc} size="small" variant="outlined" label={doc} />
              ))}
          {many && (
            <Chip
              size="small"
              color={group.unread ? "primary" : "default"}
              label={`${group.items.length} updates${group.unread ? ` · ${group.unread} new` : ""}`}
              deleteIcon={
                <ExpandMoreIcon
                  sx={{
                    transform: expanded ? "rotate(180deg)" : "none",
                    transition: "transform .2s",
                  }}
                />
              }
              onDelete={onToggle}
            />
          )}
        </Stack>
      )}

      {many && (
        <Collapse in={expanded} unmountOnExit>
          <Stack
            spacing={1}
            sx={{ mt: 1.5, pl: 1.5, borderLeft: `2px solid ${SANMAR.border}` }}
          >
            {group.items.map((x) => (
              <Box key={x.id}>
                <Box sx={{ display: "flex", alignItems: "center", gap: 1 }}>
                  <Box
                    sx={{
                      width: 8,
                      height: 8,
                      borderRadius: "50%",
                      flexShrink: 0,
                      bgcolor: COLOR[x.level] || SANMAR.grey,
                    }}
                  />
                  <Typography
                    variant="body2"
                    sx={{ flexGrow: 1, fontWeight: 600 }}
                  >
                    {x.title}
                  </Typography>
                  <Typography
                    variant="caption"
                    color="text.secondary"
                    sx={{ whiteSpace: "nowrap" }}
                  >
                    {when(x.at)}
                  </Typography>
                </Box>
                <Typography
                  variant="caption"
                  color="text.secondary"
                  sx={{ pl: 2, display: "block" }}
                >
                  {firstLine(x.message)}
                </Typography>
              </Box>
            ))}
          </Stack>
        </Collapse>
      )}
    </Card>
  );
}

export default function NotificationBell() {
  const [items, setItems] = useState([]);
  const [unread, setUnread] = useState(0);
  const [open, setOpen] = useState(false);
  const [toast, setToast] = useState(null);
  const [expanded, setExpanded] = useState(() => new Set());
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

  const groups = useMemo(() => groupItems(items), [items]);

  const openGroup = async (g) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(g.key)) next.delete(g.key);
      else next.add(g.key);
      return next;
    });
    const unreadItems = g.items.filter((x) => !x.read);
    if (unreadItems.length) {
      await Promise.all(
        unreadItems.map((x) =>
          api.post(`/notifications/${x.id}/read`).catch(() => {}),
        ),
      );
      load();
    }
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
        slotProps={{
          paper: {
            sx: {
              border: `1px solid ${SANMAR.green}`,
              bgcolor: "background.default",
              maxHeight: "85vh",
            },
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
            {groups.length === 0 && (
              <Typography color="text.secondary">
                No notifications yet
              </Typography>
            )}
            {groups.map((g) => (
              <GroupCard
                key={g.key}
                group={g}
                expanded={expanded.has(g.key)}
                onToggle={() => openGroup(g)}
              />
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
              {toast.documents ? ` \u00B7 ${toast.documents}` : ""}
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
