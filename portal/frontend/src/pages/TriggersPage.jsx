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
  Typography,
} from "@mui/material";
import PlayArrowIcon from "@mui/icons-material/PlayArrow";
import PauseIcon from "@mui/icons-material/Pause";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import InfoIcon from "@mui/icons-material/Info";
import ErrorIcon from "@mui/icons-material/Error";
import { DataGrid } from "@mui/x-data-grid";
import api, { errorText } from "../api";
import { SANMAR } from "../theme";
import { SectionCard } from "../components/Section";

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

function TriggerCard({ t, onRun, onToggle, busy }) {
  return (
    <Card sx={{ p: 2.5 }}>
      <Box
        sx={{ display: "flex", alignItems: "center", gap: 1, flexWrap: "wrap" }}
      >
        <Chip
          size="small"
          label={t.use_case}
          color="primary"
          variant="outlined"
        />
        <Typography variant="h6" sx={{ flexGrow: 1 }}>
          {t.name}
        </Typography>
        {t.running ? (
          <Chip
            size="small"
            color="warning"
            icon={<CircularProgress size={12} />}
            label="Running now"
          />
        ) : t.paused ? (
          <Chip size="small" label="Paused" />
        ) : (
          <Chip
            size="small"
            color="success"
            variant="outlined"
            label="Active"
          />
        )}
      </Box>
      <Typography color="text.secondary" sx={{ mt: 1 }}>
        {t.what}
      </Typography>
      <Box
        sx={{
          display: "grid",
          gap: 2,
          mt: 2,
          gridTemplateColumns: { xs: "1fr 1fr", md: "repeat(4, 1fr)" },
        }}
      >
        <Box>
          <Typography variant="body2" color="text.secondary">
            Schedule
          </Typography>
          <Typography fontWeight={600}>{t.schedule}</Typography>
        </Box>
        <Box>
          <Typography variant="body2" color="text.secondary">
            Last run
          </Typography>
          <Typography fontWeight={600}>{when(t.last?.started)}</Typography>
        </Box>
        <Box>
          <Typography variant="body2" color="text.secondary">
            Result
          </Typography>
          <ResultChip result={t.last?.result} />
        </Box>
        <Box>
          <Typography variant="body2" color="text.secondary">
            Next run
          </Typography>
          <Typography fontWeight={600}>
            {t.paused ? "Paused" : when(t.next_run)}
          </Typography>
        </Box>
      </Box>
      {t.last?.message && (
        <Typography
          variant="body2"
          sx={{
            mt: 1.5,
            color: t.last.result === "failed" ? "error.main" : SANMAR.light,
          }}
        >
          {t.last.message}
        </Typography>
      )}
      <Stack
        direction="row"
        spacing={1}
        sx={{ mt: 2, justifyContent: "flex-end" }}
      >
        <Button
          size="small"
          variant="outlined"
          disabled={busy}
          startIcon={t.paused ? <PlayArrowIcon /> : <PauseIcon />}
          onClick={() => onToggle(t)}
        >
          {t.paused ? "Resume" : "Pause"}
        </Button>
        <Button
          size="small"
          variant="contained"
          disabled={busy || t.running}
          startIcon={<PlayArrowIcon />}
          onClick={() => onRun(t)}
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

  return (
    <Stack spacing={2}>
      <Box>
        <Typography variant="h4">Triggers</Typography>
        <Typography color="text.secondary">
          When each bot runs by itself - and what it did last time
        </Typography>
      </Box>
      {error && (
        <Alert severity="error" onClose={() => setError("")}>
          {error}
        </Alert>
      )}
      <Box
        sx={{
          display: "grid",
          gap: 2,
          gridTemplateColumns: { xs: "1fr", lg: "1fr 1fr" },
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
      <SectionCard title="Recent Runs">
        <Box sx={{ height: 420 }}>
          <DataGrid
            rows={runs}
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
