import { useEffect, useMemo, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  Chip,
  CircularProgress,
  InputAdornment,
  Stack,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from "@mui/material";
import SearchIcon from "@mui/icons-material/Search";
import SmartToyIcon from "@mui/icons-material/SmartToy";
import PersonIcon from "@mui/icons-material/Person";
import api, { errorText } from "../api";
import { SANMAR } from "../theme";
import { SectionCard, StatTile } from "../components/Section";
import OrderDialog from "../components/OrderDialog";
import ReceiptDialog from "../components/ReceiptDialog";
import { d } from "../utils/format";
import PageHeader from "../components/PageHeader";
import { useAuth } from "../auth/AuthContext";
import { can } from "../auth/permissions";

const EVENTS = [
  [/To-Do done/i, "Task Done", "success"],
  [/Escalation/i, "Escalation", "error"],
  [/below minimum|replenishment|Low-stock order/i, "Low Stock", "error"],
  [/RFQ emailed/i, "RFQ Sent", "primary"],
  [/Quotation email received/i, "Quote Received", "info"],
  [/extracted by AI/i, "AI Extraction", "secondary"],
  [/comparison ready/i, "Comparison", "secondary"],
  [/selection APPROVED/i, "Approved", "success"],
  [/selection REJECTED/i, "Rejected", "error"],
  [/Purchase Order confirmed/i, "PO Confirmed", "success"],
  [/RFQ cancelled/i, "Cancelled", "error"],
  [/received at gate/i, "Challan Received", "info"],
  [/Goods received/i, "Goods Received", "success"],
  [/backorder/i, "Backorder", "warning"],
  [/reminder/i, "Reminder", "warning"],
  [/assigned you/i, "Task Assigned", "warning"],
  [/Purchase Order created/i, "RFQ Drafted", "default"],
];
const classify = (text) => {
  const hit = EVENTS.find(([re]) => re.test(text));
  return hit
    ? { label: hit[1], color: hit[2] }
    : { label: "Update", color: "default" };
};

const toText = (html) => {
  const withBreaks = (html || "")
    .replace(/<br\s*\/?>/gi, "\n")
    .replace(/<\/p>/gi, "\n");
  return new DOMParser()
    .parseFromString(withBreaks, "text/html")
    .body.textContent.replace(/\n{2,}/g, "\n")
    .trim();
};

// Odoo's "Dear X, VAAHINI has just assigned you the following activity ..." -> one clear line
const ACTIVITY_RE =
  /Dear\s+(.+?)\s*,.*?Document:\s*"?([^"]+?)"?\s*\(.*?Summary:\s*(.+?)\s*Deadline:\s*(\d{1,2})\/(\d{1,2})\/(\d{4})/s;
const tidy = (text) => {
  const m = text.match(ACTIVITY_RE);
  if (!m) return text;
  const due = new Date(+m[6], +m[4] - 1, +m[5]).toLocaleDateString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
  return `${m[3].replace(/^\s*Escalation:\s*/i, "").trim()} - assigned to ${m[1].trim()} (due ${due})`;
};

const toDate = (s) => new Date(s.replace(" ", "T") + "Z");
const dayLabel = (s) =>
  toDate(s).toLocaleDateString("en-IN", {
    weekday: "long",
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
const timeLabel = (s) =>
  toDate(s).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
const openApprovals = () =>
  window.dispatchEvent(new Event("vaahini:open-approvals"));

// Both columns share one height on large screens and scroll inside themselves
const PANEL_HEIGHT = { lg: "calc(100vh - 330px)" };
const scrollArea = {
  flexGrow: 1,
  minHeight: 0,
  overflowY: "auto",
  pr: 1,
  maxHeight: { xs: "70vh", lg: "none" },
};

function EventItem({ e, onOpen }) {
  const [open, setOpen] = useState(false);
  const lines = e.body.split("\n");
  const long = lines.length > 3 || e.body.length > 300;
  const shown = open ? e.body : lines.slice(0, 3).join("\n").slice(0, 300);
  return (
    <Box
      sx={{
        borderLeft: `3px solid ${e.by_bot ? SANMAR.lime : SANMAR.grey}`,
        pl: 2,
        py: 0.75,
      }}
    >
      <Box
        sx={{ display: "flex", alignItems: "center", gap: 1, flexWrap: "wrap" }}
      >
        <Typography
          variant="body2"
          color="text.secondary"
          sx={{ minWidth: 66 }}
        >
          {timeLabel(e.date)}
        </Typography>
        <Chip size="small" label={e.event.label} color={e.event.color} />
        {e.docs.map((doc) => (
          <Chip
            key={doc.document}
            size="small"
            variant="outlined"
            label={doc.document}
            clickable
            onClick={() => onOpen(doc.kind, doc.res_id)}
          />
        ))}
        <Box sx={{ flexGrow: 1 }} />
        {e.by_bot ? (
          <SmartToyIcon fontSize="small" sx={{ color: "primary.main" }} />
        ) : (
          <PersonIcon fontSize="small" color="disabled" />
        )}
        <Typography
          variant="body2"
          sx={{
            color: e.by_bot ? "primary.main" : "text.secondary",
            fontWeight: 600,
          }}
        >
          {e.author}
        </Typography>
      </Box>
      <Typography variant="body2" sx={{ mt: 0.5, whiteSpace: "pre-line" }}>
        {shown}
        {long && !open ? " ..." : ""}
      </Typography>
      {long && (
        <Button
          size="small"
          onClick={() => setOpen(!open)}
          sx={{ p: 0, mt: 0.25, minWidth: 0 }}
        >
          {open ? "Show less" : "Show more"}
        </Button>
      )}
    </Box>
  );
}

function TaskCard({ t, today, onOpenDoc, onChanged }) {
  const [marking, setMarking] = useState(false);
  const [feedback, setFeedback] = useState("");
  const { user } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const late = t.due < today;
  const isApproval = /Approve supplier selection|Confirm goods receipt/i.test(
    t.task,
  );
  const isReorder = /replenishment/i.test(t.task);

  const markDone = async () => {
    setBusy(true);
    setError("");
    try {
      await api.post(`/approvals/tasks/${t.id}/done`, { feedback });
      onChanged();
    } catch (e) {
      setError(errorText(e));
      setBusy(false);
    }
  };

  return (
    <Card
      sx={{
        p: 1.5,
        flexShrink: 0,
        borderColor: late ? "error.main" : undefined,
      }}
    >
      <Typography sx={{ fontWeight: 700 }}>{t.task}</Typography>
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 1,
          my: 1,
          flexWrap: "wrap",
        }}
      >
        <Chip
          size="small"
          variant="outlined"
          label={t.document}
          clickable
          onClick={() =>
            onOpenDoc(
              t.res_model === "stock.picking" ? "Receipt" : "Purchase",
              t.res_id,
            )
          }
        />
        <Chip
          size="small"
          color={late ? "error" : "warning"}
          variant={late ? "filled" : "outlined"}
          label={late ? `Overdue - due ${d(t.due)}` : `Due ${d(t.due)}`}
        />
      </Box>
      <Typography variant="body2" color="text.secondary">
        {t.note}
      </Typography>
      <Typography variant="body2" sx={{ mt: 1 }}>
        Assigned to <b>{t.assigned_to}</b>
      </Typography>

      {error && (
        <Alert severity="error" sx={{ mt: 1 }}>
          {error}
        </Alert>
      )}
      {marking ? (
        <Stack spacing={1} sx={{ mt: 1.5 }}>
          <TextField
            size="small"
            fullWidth
            autoFocus
            label="What was done? (saved in the ERP)"
            value={feedback}
            onChange={(e) => setFeedback(e.target.value)}
          />
          <Stack
            direction="row"
            spacing={1}
            sx={{ justifyContent: "flex-end" }}
          >
            <Button
              size="small"
              onClick={() => setMarking(false)}
              disabled={busy}
            >
              Cancel
            </Button>
            <Button
              size="small"
              variant="contained"
              onClick={markDone}
              disabled={busy}
              startIcon={busy ? <CircularProgress size={14} /> : null}
            >
              Confirm done
            </Button>
          </Stack>
        </Stack>
      ) : (
        <Stack
          direction="row"
          spacing={1}
          sx={{ mt: 1.5, justifyContent: "flex-end" }}
        >
          {isApproval && can(user, "approvals.view") && (
            <Button size="small" variant="contained" onClick={openApprovals}>
              Open approval
            </Button>
          )}
          {isReorder && can(user, "approve.lowstock") && (
            <Button size="small" variant="contained" onClick={openApprovals}>
              Choose vendor
            </Button>
          )}
          {can(user, "tasks.done") && (
            <Button
              size="small"
              variant="outlined"
              onClick={() => setMarking(true)}
            >
              Mark done
            </Button>
          )}
        </Stack>
      )}
    </Card>
  );
}

export default function ActivityPage() {
  const [feed, setFeed] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [error, setError] = useState("");
  const [who, setWho] = useState("all");
  const [kind, setKind] = useState("all");
  const [search, setSearch] = useState("");
  const [po, setPo] = useState(null);
  const [receipt, setReceipt] = useState(null);

  const load = async () => {
    try {
      const [f, t] = await Promise.all([
        api.get("/activity/feed"),
        api.get("/activity/tasks"),
      ]);
      setFeed(f.data);
      setTasks(t.data);
      setError("");
    } catch (e) {
      setError(errorText(e));
    }
  };

  useEffect(() => {
    load();
    const t = setInterval(load, 30000);
    return () => clearInterval(t);
  }, []);

  const events = useMemo(() => {
    const map = new Map();
    for (const f of feed) {
      const key = `${f.date}|${f.text}`;
      if (!map.has(key)) {
        const raw = toText(f.text);
        map.set(key, { ...f, body: tidy(raw), event: classify(raw), docs: [] });
      }
      map
        .get(key)
        .docs.push({ document: f.document, kind: f.kind, res_id: f.res_id });
    }
    return [...map.values()];
  }, [feed]);

  const q = search.trim().toLowerCase();
  const shown = events.filter(
    (e) =>
      (who === "all" || (who === "bot") === e.by_bot) &&
      (kind === "all" || e.docs.some((x) => x.kind === kind)) &&
      (!q ||
        e.body.toLowerCase().includes(q) ||
        e.event.label.toLowerCase().includes(q) ||
        e.docs.some((x) => x.document.toLowerCase().includes(q))),
  );

  const days = [];
  for (const e of shown) {
    const label = dayLabel(e.date);
    if (!days.length || days[days.length - 1].label !== label)
      days.push({ label, items: [] });
    days[days.length - 1].items.push(e);
  }

  const today = new Date().toISOString().slice(0, 10);
  const botCount = events.filter((e) => e.by_bot).length;
  const overdue = tasks.filter((t) => t.due < today).length;
  const openDoc = (k, id) => (k === "Receipt" ? setReceipt(id) : setPo(id));

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Activity"
        subtitle="Everything the bots and people did in the ERP, and what is waiting for a person"
        onRefresh={load}
      />

      <Box
        sx={{
          display: "grid",
          gap: 1.5,
          gridTemplateColumns: { xs: "repeat(2, 1fr)", lg: "repeat(4, 1fr)" },
        }}
      >
        <StatTile label="Events" value={events.length} />
        <StatTile label="By Bot" value={botCount} tone="good" />
        <StatTile
          label="Open Tasks"
          value={tasks.length}
          tone={tasks.length ? "warn" : "good"}
        />
        <StatTile
          label="Overdue Tasks"
          value={overdue}
          tone={overdue ? "danger" : "good"}
        />
      </Box>

      {error && <Alert severity="error">{error}</Alert>}

      <Box
        sx={{
          display: "grid",
          gap: 2,
          gridTemplateColumns: { xs: "1fr", lg: "2fr 1fr" },
          height: PANEL_HEIGHT,
          minHeight: { lg: 480 },
        }}
      >
        <SectionCard title="Activity Feed" sx={{ minHeight: 0 }}>
          <Stack
            direction="row"
            sx={{ flexWrap: "wrap", gap: 1.5, flexShrink: 0 }}
          >
            <ToggleButtonGroup
              exclusive
              size="small"
              color="primary"
              value={who}
              onChange={(_, v) => v && setWho(v)}
            >
              <ToggleButton value="all">All</ToggleButton>
              <ToggleButton value="bot">Bot</ToggleButton>
              <ToggleButton value="human">Human</ToggleButton>
            </ToggleButtonGroup>
            <ToggleButtonGroup
              exclusive
              size="small"
              color="primary"
              value={kind}
              onChange={(_, v) => v && setKind(v)}
            >
              <ToggleButton value="all">All</ToggleButton>
              <ToggleButton value="Purchase">Purchase</ToggleButton>
              <ToggleButton value="Receipt">Receipt</ToggleButton>
            </ToggleButtonGroup>
            <TextField
              size="small"
              placeholder="Search P00026, vendor, reminder..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              sx={{ minWidth: 240, flexGrow: 1 }}
              slotProps={{
                input: {
                  startAdornment: (
                    <InputAdornment position="start">
                      <SearchIcon />
                    </InputAdornment>
                  ),
                },
              }}
            />
          </Stack>
          <Box sx={scrollArea}>
            {shown.length === 0 && (
              <Typography color="text.secondary" sx={{ py: 2 }}>
                No activity matches your filters
              </Typography>
            )}
            {days.map((day, i) => (
              <Box key={day.label} sx={{ mb: i === days.length - 1 ? 0 : 2 }}>
                <Typography
                  sx={{ color: "success.main", fontWeight: 700, mb: 1 }}
                >
                  {day.label}
                </Typography>
                <Stack spacing={1}>
                  {day.items.map((e, j) => (
                    <EventItem key={j} e={e} onOpen={openDoc} />
                  ))}
                </Stack>
              </Box>
            ))}
          </Box>
        </SectionCard>

        <SectionCard
          title="Tasks Waiting for a Person"
          action={
            tasks.length > 0 && (
              <Chip size="small" variant="outlined" label={tasks.length} />
            )
          }
          sx={{ minHeight: 0 }}
        >
          <Stack spacing={1.5} sx={scrollArea}>
            {tasks.length === 0 && (
              <Typography color="text.secondary">
                Nothing waiting - all clear
              </Typography>
            )}
            {tasks.map((t) => (
              <TaskCard
                key={t.id}
                t={t}
                today={today}
                onOpenDoc={openDoc}
                onChanged={load}
              />
            ))}
          </Stack>
        </SectionCard>
      </Box>

      <OrderDialog id={po} onClose={() => setPo(null)} />
      <ReceiptDialog id={receipt} onClose={() => setReceipt(null)} />
    </Stack>
  );
}
