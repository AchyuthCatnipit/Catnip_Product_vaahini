import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Dialog,
  DialogContent,
  DialogTitle,
  IconButton,
  Stack,
  Tooltip,
  Typography,
} from "@mui/material";
import CloseIcon from "@mui/icons-material/Close";
import AttachFileIcon from "@mui/icons-material/AttachFile";
import OpenInNewIcon from "@mui/icons-material/OpenInNew";
import { DataGrid } from "@mui/x-data-grid";
import api, { errorText } from "../api";
import { PickStatus } from "./Chips";
import { History } from "./OrderDialog";
import { d, dt, num } from "../utils/format";

function Field({ label, value, color }) {
  return (
    <Box>
      <Typography variant="body2" color="text.secondary">
        {label}
      </Typography>
      <Typography fontWeight={600} sx={{ color }}>
        {value || "-"}
      </Typography>
    </Box>
  );
}

function Heading({ children }) {
  return (
    <Typography variant="h6" sx={{ mt: 1, mb: 1, color: "success.main" }}>
      {children}
    </Typography>
  );
}

// Loads one receipt; reload() is used by the page's Refresh button
export function useReceipt(id) {
  const [r, setR] = useState(null);
  const [error, setError] = useState("");
  const load = useCallback(async () => {
    if (!id) return;
    setError("");
    try {
      const x = await api.get(`/inventory/receipts/${id}`);
      setR(x.data);
    } catch (e) {
      setError(errorText(e));
    }
  }, [id]);
  useEffect(() => {
    setR(null);
    load();
  }, [load]);
  return { r, error, reload: load };
}

// The receipt details - shared by the pop-up and the full page
export function ReceiptView({ r }) {
  const [fileError, setFileError] = useState("");
  const lines = (r.lines || []).map((l, i) => ({
    id: i,
    ...l,
    diff: l.done - l.demand,
  }));

  const openFile = async (a) => {
    setFileError("");
    try {
      const res = await api.get(`/inventory/attachments/${a.id}`, {
        responseType: "blob",
      });
      window.open(URL.createObjectURL(res.data), "_blank");
    } catch (e) {
      setFileError(`Could not open ${a.name}: ${errorText(e)}`);
    }
  };

  return (
    <Stack spacing={3}>
      <Box
        sx={{
          display: "grid",
          gap: 2,
          gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
        }}
      >
        <Field label="Vendor" value={r.vendor} />
        <Field label="Purchase Order" value={r.po} />
        <Field label="Scheduled" value={d(r.scheduled)} />
        <Field label="Done On" value={r.done_on ? dt(r.done_on) : "-"} />
        <Field
          label="Backorder Of"
          value={r.backorder_of}
          color={r.backorder_of ? "warning.main" : undefined}
        />
      </Box>

      <Box>
        <Heading>Products</Heading>
        <Box sx={{ height: Math.min(140 + lines.length * 40, 340) }}>
          <DataGrid
            rows={lines}
            density="compact"
            hideFooter
            disableRowSelectionOnClick
            columns={[
              {
                field: "product",
                headerName: "Product",
                flex: 1.6,
                minWidth: 220,
              },
              {
                field: "demand",
                headerName: "Ordered",
                width: 100,
                type: "number",
                renderCell: (p) => num(p.row.demand),
              },
              {
                field: "done",
                headerName: "Received",
                width: 100,
                type: "number",
                renderCell: (p) =>
                  r.status === "Done" ? num(p.row.done) : "-",
              },
              {
                field: "diff",
                headerName: "Difference",
                width: 130,
                renderCell: (p) => {
                  const v = p.row.diff;
                  if (r.status !== "Done" || v === 0) return "-";
                  return (
                    <Typography
                      sx={{
                        color: v < 0 ? "warning.main" : "error.main",
                        fontWeight: 700,
                      }}
                    >
                      {v > 0 ? `+${num(v)} excess` : `${num(v)} short`}
                    </Typography>
                  );
                },
              },
              { field: "status", headerName: "Status", width: 100 },
            ]}
          />
        </Box>
      </Box>

      <Box>
        <Heading>Attached Documents</Heading>
        {fileError && (
          <Alert severity="error" sx={{ mb: 1 }}>
            {fileError}
          </Alert>
        )}
        {(r.attachments || []).length === 0 ? (
          <Typography color="text.secondary">No documents attached</Typography>
        ) : (
          <Stack direction="row" sx={{ flexWrap: "wrap", gap: 1 }}>
            {r.attachments.map((a) => (
              <Button
                key={a.id}
                variant="outlined"
                startIcon={<AttachFileIcon />}
                onClick={() => openFile(a)}
              >
                {a.name.replace(/^[A-Za-z0-9]{8}_/, "")}
              </Button>
            ))}
          </Stack>
        )}
      </Box>

      <Box>
        <Heading>History</Heading>
        <History items={r.history} />
      </Box>
    </Stack>
  );
}

export default function ReceiptDialog({ id, onClose }) {
  const navigate = useNavigate();
  const { r, error } = useReceipt(id);

  return (
    <Dialog open={!!id} onClose={onClose} fullWidth maxWidth="md">
      <DialogTitle sx={{ display: "flex", alignItems: "center", gap: 2 }}>
        <Typography variant="h5" sx={{ flexGrow: 1 }}>
          {r ? r.reference : "Loading..."}
        </Typography>
        {r && <PickStatus value={r.status} />}
        <Tooltip title="Open as full page">
          <IconButton
            onClick={() => {
              onClose();
              navigate(`/inventory/receipt/${id}`);
            }}
          >
            <OpenInNewIcon />
          </IconButton>
        </Tooltip>
        <IconButton onClick={onClose}>
          <CloseIcon />
        </IconButton>
      </DialogTitle>
      <DialogContent dividers>
        {error && (
          <Alert severity="error" sx={{ mb: 2 }}>
            {error}
          </Alert>
        )}
        {!r && !error && (
          <Box sx={{ display: "flex", justifyContent: "center", py: 6 }}>
            <CircularProgress />
          </Box>
        )}
        {r && <ReceiptView r={r} />}
      </DialogContent>
    </Dialog>
  );
}
