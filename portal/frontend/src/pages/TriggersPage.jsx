import { useEffect, useRef, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Card,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Stack,
  Tooltip,
  Typography,
} from "@mui/material";
import PlayArrowIcon from "@mui/icons-material/PlayArrow";
import PauseIcon from "@mui/icons-material/Pause";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import InfoIcon from "@mui/icons-material/Info";
import ErrorIcon from "@mui/icons-material/Error";
import DataGrid from "../components/AppGrid";
import api, { errorText } from "../api";
import { SANMAR } from "../theme";
import { SectionCard, StatTile } from "../components/Section";
import PageHeader from "../components/PageHeader";

const RESULT = {
  ok: ["Done", "success"],
  skipped: ["Nothing to do", "default"],
  failed: ["Failed", "error"],
  running: ["Running", "warning"],
};
const when = (s) =>
  s
    ? new Date(s).toLocaleString("en-IN", {
        day: "2-digit",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "-";

const OUTCOME = {
  ok: {
    title: "Completed",
    icon: <CheckCircleIcon sx={{ color: "#5FD34A", fontSize: 40 }} />,
    color: "#5FD34A",
  },
  skipped: {
    title: "Already done - nothing new to do",
    icon: <InfoIcon sx={{ color: "#29B6F6", fontSize: 40 }} />,
    color: "#29B6F6",
  },
  failed: {
    title: "Failed",
    icon: <ErrorIcon sx={{ color: "#F44336", fontSize: 40 }} />,
    color: "#F44336",
  },
};

function ResultChip({ result }) {
  const [label, color] = RESULT[result] || [result || "Never run", "default"];
  return (
    <Chip
      size="small"
      label={label}
      color={color}
      variant={result === "skipped" ? "outlined" : "filled"}
    />
  );
}

function RunDialog({ run, onHide, onClose }) {
  if (!run) return null;
  const outcome = run.result ? OUTCOME[run.result] : null;
  return (
    <Dialog
      open={run.visible}
      onClose={outcome ? onClose : undefined}
      fullWidth
      maxWidth="sm"
      PaperProps={{
        sx: {
          border: `1px solid ${outcome ? outcome.color : SANMAR.green}`,
          bgcolor: "background.default",
        },
      }}
    >
      <DialogTitle sx={{ display: "flex", alignItems: "center", gap: 2 }}>
        {outcome ? outcome.icon : <CircularProgress size={32} />}
        <Box>
          <Typography
            variant="h6"
            sx={{
              color: outcome ? outcome.color : "primary.main",
              lineHeight: 1.2,
            }}
          >
            {outcome ? outcome.title : "Running..."}
          </Typography>
          <Typography color="text.secondary">{run.name}</Typography>
        </Box>
      </DialogTitle>
      <DialogContent dividers>
        {outcome ? (
          <>
            <Typography sx={{ fontSize: "1.1rem", fontWeight: 600 }}>
              {run.message || "-"}
            </Typography>
            {run.result === "failed" && (
              <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
                Details are in Recent Runs below and in the logs folder.
              </Typography>
            )}
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1.5 }}>
              Took {run.seconds ?? 0} seconds
            </Typography>
          </>
        ) : (
          <>
            <Typography sx={{ fontWeight: 600 }}>
              What this bot does:
            </Typography>
            <Typography color="text.secondary" sx={{ mt: 0.5 }}>
              {run.what}
            </Typography>
            <Alert severity="info" variant="outlined" sx={{ mt: 2 }}>
              Steps with AI can take a few minutes. You can hide this window -
              the result will pop up when the bot finishes.
            </Alert>
          </>
        )}
      </DialogContent>
      <DialogActions sx={{ px: 3, py: 2 }}>
        {outcome ? (
          <Button variant="contained" onClick={onClose} sx={{ minWidth: 100 }}>
            OK
          </Button>
        ) : (
          <Button variant="outlined" onClick={onHide}>
            Hide
          </Button>
        )}
      </DialogActions>
    </Dialog>
  );
}

const STATUS_COLOR = {
  running: "#FFB020",
  paused: "#8A8F98",
  active: "#5FD34A",
};

// One compact tile per bot: name, status, last result, last / next run, short message, Pause + Run now
function TriggerCard({ t, onRun, onToggle, busy }) {
  const status = t.running ? "running" : t.paused ? "paused" : "active";
  const failed = t.last?.result === "failed";
  return (
    <Card
      sx={{
        p: 1.5,
        display: "flex",
        flexDirection: "column",
        gap: 1,
        borderLeft: `3px solid ${failed ? "#F44336" : STATUS_COLOR[status]}`,
      }}
    >
      <Box
        sx={{ display: "flex", alignItems: "center", gap: 0.75, minWidth: 0 }}
      >
        <Chip
          size="small"
          label={t.use_case}
          color="primary"
          variant="outlined"
          sx={{ height: 20, fontSize: "0.7rem" }}
        />
        <Typography noWrap sx={{ fontWeight: 700, flexGrow: 1, minWidth: 0 }}>
          {t.name.replace(/^.*?·\s*/, "")}
        </Typography>
        {status === "running" && (
          <CircularProgress size={12} sx={{ color: STATUS_COLOR.running }} />
        )}
        <Tooltip
          arrow
          placement="bottom-end"
          title={
            <Box sx={{ p: 0.5 }}>
              <Typography sx={{ fontWeight: 700, fontSize: "0.85rem" }}>
                What this bot does
              </Typography>
              <Typography sx={{ fontSize: "0.8rem", mt: 0.5 }}>
                {t.what}
              </Typography>
              <Typography sx={{ fontSize: "0.75rem", mt: 0.75, opacity: 0.8 }}>
                Status:{" "}
                {status === "running"
                  ? "Running now"
                  : status === "paused"
                    ? "Paused"
                    : "Active"}{" "}
                · {t.schedule}
              </Typography>
            </Box>
          }
        >
          <InfoIcon
            sx={{
              fontSize: 20,
              color: SANMAR.green,
              cursor: "help",
              flexShrink: 0,
            }}
          />
        </Tooltip>
      </Box>

      <Box
        sx={{ display: "flex", alignItems: "center", gap: 1, flexWrap: "wrap" }}
      >
        <ResultChip result={t.last?.result} />
        <Typography variant="caption" color="text.secondary">
          {t.schedule}
        </Typography>
      </Box>

      <Box sx={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 0.5 }}>
        <Box>
          <Typography variant="caption" color="text.secondary">
            Last run
          </Typography>
          <Typography variant="body2" sx={{ fontWeight: 600 }}>
            {when(t.last?.started)}
          </Typography>
        </Box>
        <Box>
          <Typography variant="caption" color="text.secondary">
            Next run
          </Typography>
          <Typography variant="body2" sx={{ fontWeight: 600 }}>
            {t.paused ? "Paused" : when(t.next_run)}
          </Typography>
        </Box>
      </Box>

      <Tooltip title={t.last?.message || ""}>
        <Typography
          variant="caption"
          noWrap
          sx={{ color: failed ? "error.main" : SANMAR.light, minHeight: 18 }}
        >
          {t.running
            ? "Running now - result will show here when it finishes"
            : !t.last
              ? "Never run"
              : t.last.message || "-"}
        </Typography>
      </Tooltip>

      <Stack
        direction="row"
        spacing={1}
        sx={{ justifyContent: "flex-end", mt: "auto" }}
      >
        <Button
          size="small"
          variant="outlined"
          disabled={busy}
          startIcon={t.paused ? <PlayArrowIcon /> : <PauseIcon />}
          onClick={() => onToggle(t)}
          sx={{ py: 0.25 }}
        >
          {t.paused ? "Resume" : "Pause"}
        </Button>
        <Button
          size="small"
          variant="contained"
          disabled={busy || t.running}
          startIcon={<PlayArrowIcon />}
          onClick={() => onRun(t)}
          sx={{ py: 0.25 }}
        >
          Run now
        </Button>
      </Stack>
    </Card>
  );
}

export default function TriggersPage() {
  const [triggers, setTriggers] = useState([]);
  const [runs, setRuns] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [run, setRun] = useState(null); // the Run now pop-up
  const [failedOnly, setFailedOnly] = useState(false);
  const runRef = useRef(null);
  runRef.current = run;

  const load = async () => {
    try {
      const [t, h] = await Promise.all([
        api.get("/triggers"),
        api.get("/triggers/history"),
      ]);
      setTriggers(t.data);
      setRuns(
        h.data.map((r, i) => ({
          id: i,
          ...r,
          name: t.data.find((x) => x.id === r.trigger)?.name || r.trigger,
        })),
      );
      return t.data;
    } catch (e) {
      setError(errorText(e));
      return null;
    }
  };

  useEffect(() => {
    load();
    const t = setInterval(load, 10000);
    return () => clearInterval(t);
  }, []);

  // while a Run now is in progress, check every 3 seconds until the bot has finished
  useEffect(() => {
    if (!run || run.result) return;
    const timer = setInterval(async () => {
      const list = await load();
      const cur = runRef.current;
      const t = list?.find((x) => x.id === cur?.id);
      if (!t || t.running || !t.last?.started) return;
      if (new Date(t.last.started).getTime() < cur.clickedAt - 5000) return;
      if (!["ok", "skipped", "failed"].includes(t.last.result)) return;
      setRun({
        ...cur,
        result: t.last.result,
        message: t.last.message,
        seconds: t.last.seconds,
        visible: true,
      });
    }, 3000);
    return () => clearInterval(timer);
  }, [run?.id, run?.result]);

  const onRun = async (t) => {
    setBusy(true);
    try {
      await api.post(`/triggers/${t.id}/run`);
      setRun({
        id: t.id,
        name: t.name,
        what: t.what,
        clickedAt: Date.now(),
        visible: true,
      });
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  const onToggle = async (t) => {
    setBusy(true);
    try {
      await api.post(`/triggers/${t.id}/${t.paused ? "resume" : "pause"}`);
      await load();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  // ---- tiles
  const active = triggers.filter((x) => !x.paused).length;
  const paused = triggers.length - active;
  const runningNow = triggers.filter((x) => x.running).length;
  const okRuns = runs.filter((r) => r.result === "ok").length;
  const failedRuns = runs.filter((r) => r.result === "failed").length;
  const nextUp = triggers
    .filter((x) => !x.paused && x.next_run)
    .sort((a, b) => new Date(a.next_run) - new Date(b.next_run))[0];
  const shownRuns = failedOnly
    ? runs.filter((r) => r.result === "failed")
    : runs;

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Triggers"
        subtitle="When each bot runs by itself - and what it did last time"
        onRefresh={load}
      />
      {error && (
        <Alert severity="error" onClose={() => setError("")}>
          {error}
        </Alert>
      )}
      <Box
        sx={{
          display: "grid",
          gap: 1.5,
          gridTemplateColumns: {
            xs: "repeat(2, 1fr)",
            md: "repeat(3, 1fr)",
            lg: "repeat(6, 1fr)",
          },
        }}
      >
        <StatTile
          label="Bots"
          value={triggers.length}
          hint="scheduled automations"
        />
        <StatTile
          label="Active"
          value={active}
          tone="good"
          hint={paused ? `${paused} paused` : "none paused"}
        />
        <StatTile
          label="Running Now"
          value={runningNow}
          tone={runningNow ? "warn" : undefined}
        />
        <StatTile
          label="Completed"
          value={okRuns}
          tone="good"
          hint={`of last ${runs.length} runs`}
        />
        <StatTile
          label="Failed"
          value={failedRuns}
          tone={failedRuns ? "danger" : "good"}
          hint={
            failedOnly
              ? "showing failed only - click to show all"
              : "click to show only failed runs"
          }
          onClick={() => setFailedOnly(!failedOnly)}
        />
        <StatTile
          label="Next Run"
          value={
            nextUp
              ? new Date(nextUp.next_run).toLocaleTimeString("en-IN", {
                  hour: "2-digit",
                  minute: "2-digit",
                })
              : "-"
          }
          hint={nextUp ? nextUp.name.replace(/^.*?·\s*/, "") : ""}
        />
      </Box>
      <Box
        sx={{
          display: "grid",
          gap: 1.5,
          gridTemplateColumns: "repeat(auto-fill, minmax(260px, 1fr))",
        }}
      >
        {triggers.map((t) => (
          <TriggerCard
            key={t.id}
            t={t}
            onRun={onRun}
            onToggle={onToggle}
            busy={busy}
          />
        ))}
      </Box>
      <SectionCard
        title={failedOnly ? "Recent Runs - failed only" : "Recent Runs"}
      >
        <Box sx={{ height: 420 }}>
          <DataGrid
            rows={shownRuns}
            density="compact"
            disableRowSelectionOnClick
            columns={[
              {
                field: "started",
                headerName: "Started",
                width: 150,
                renderCell: (p) => when(p.row.started),
              },
              { field: "name", headerName: "Trigger", width: 260 },
              {
                field: "result",
                headerName: "Result",
                width: 140,
                renderCell: (p) => <ResultChip result={p.row.result} />,
              },
              {
                field: "seconds",
                headerName: "Time (s)",
                width: 90,
                type: "number",
              },
              {
                field: "message",
                headerName: "Message",
                flex: 1,
                minWidth: 300,
              },
            ]}
          />
        </Box>
      </SectionCard>

      <RunDialog
        run={run}
        onHide={() => setRun({ ...run, visible: false })}
        onClose={() => setRun(null)}
      />
    </Stack>
  );
}
