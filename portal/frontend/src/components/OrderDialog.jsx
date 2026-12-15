import { useEffect, useState } from "react";
import {
  Alert,
  Box,
  Card,
  Chip,
  CircularProgress,
  Dialog,
  DialogContent,
  DialogTitle,
  IconButton,
  Stack,
  Typography,
} from "@mui/material";
import CloseIcon from "@mui/icons-material/Close";
import SmartToyIcon from "@mui/icons-material/SmartToy";
import { DataGrid } from "@mui/x-data-grid";
import api, { errorText } from "../api";
import { SANMAR } from "../theme";
import { PickStatus, PoStatus, ReceiptStatus, billingLabel } from "./Chips";
import { d, dt, inr } from "../utils/format";

function Field({ label, value }) {
  return (
    <Box>
      <Typography variant="body2" color="text.secondary">
        {label}
      </Typography>
      <Typography fontWeight={600}>{value || "-"}</Typography>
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

export function History({ items }) {
  if (!items?.length)
    return <Typography color="text.secondary">No history yet</Typography>;
  return (
    <Stack spacing={1.5}>
      {items.map((h, i) => {
        const bot = (h.author || "").includes("VAAHINI");
        return (
          <Box
            key={i}
            sx={{
              borderLeft: `3px solid ${bot ? SANMAR.lime : SANMAR.border}`,
              pl: 2,
              py: 0.5,
            }}
          >
            <Box
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 1,
                flexWrap: "wrap",
              }}
            >
              {bot && (
                <SmartToyIcon fontSize="small" sx={{ color: "primary.main" }} />
              )}
              <Typography
                fontWeight={700}
                sx={{ color: bot ? "primary.main" : "text.primary" }}
              >
                {h.author || "System"}
              </Typography>
              <Typography variant="body2" color="text.secondary">
                {dt(h.date)}
              </Typography>
              {h.type && (
                <Chip size="small" label={h.type} variant="outlined" />
              )}
            </Box>
            <Typography
              variant="body2"
              sx={{ mt: 0.5, whiteSpace: "pre-line" }}
            >
              {h.text}
            </Typography>
          </Box>
        );
      })}
    </Stack>
  );
}

export default function OrderDialog({ id, onClose }) {
  const [o, setO] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!id) return;
    setO(null);
    setError("");
    api
      .get(`/purchase/orders/${id}`)
      .then((r) => setO(r.data))
      .catch((e) => setError(errorText(e)));
  }, [id]);

  const lines = (o?.lines || []).map((l, i) => ({
    id: i,
    ...l,
    taxes: l.taxes.join(", "),
  }));

  return (
    <Dialog
      open={!!id}
      onClose={onClose}
      fullWidth
      maxWidth="lg"
      PaperProps={{
        sx: {
          border: `1px solid ${SANMAR.border}`,
          bgcolor: "background.default",
        },
      }}
    >
      <DialogTitle sx={{ display: "flex", alignItems: "center", gap: 2 }}>
        <Typography variant="h5" sx={{ flexGrow: 1 }}>
          {o ? o.reference : "Loading..."}
        </Typography>
        {o && <PoStatus state={o.state} />}
        {o && <ReceiptStatus value={o.receipt_status} />}
        <IconButton onClick={onClose}>
          <CloseIcon />
        </IconButton>
      </DialogTitle>
      <DialogContent dividers>
        {error && <Alert severity="error">{error}</Alert>}
        {!o && !error && (
          <Box sx={{ display: "flex", justifyContent: "center", py: 6 }}>
            <CircularProgress />
          </Box>
        )}
        {o && (
          <Stack spacing={3}>
            <Box
              sx={{
                display: "grid",
                gap: 3,
                gridTemplateColumns: { xs: "1fr", md: "2fr 1fr" },
              }}
            >
              <Box
                sx={{
                  display: "grid",
                  gap: 2,
                  gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
                }}
              >
                <Field label="Vendor" value={o.vendor} />
                <Field label="Vendor Reference" value={o.vendor_ref} />
                <Field label="Source Document" value={o.source} />
                <Field label="Buyer" value={o.buyer} />
                <Field label="Order Date" value={dt(o.order_date)} />
                <Field
                  label="Confirmed On"
                  value={o.confirmed_on ? dt(o.confirmed_on) : "-"}
                />
                <Field label="Expected Arrival" value={d(o.expected_arrival)} />
                <Field
                  label="Billing Status"
                  value={billingLabel(o.billing_status)}
                />
              </Box>
              <Card sx={{ p: 2.5, alignSelf: "start" }}>
                <Box
                  sx={{
                    display: "flex",
                    justifyContent: "space-between",
                    mb: 1,
                  }}
                >
                  <Typography color="text.secondary">Untaxed Amount</Typography>
                  <Typography>{inr(o.untaxed)}</Typography>
                </Box>
                <Box
                  sx={{
                    display: "flex",
                    justifyContent: "space-between",
                    mb: 1,
                  }}
                >
                  <Typography color="text.secondary">Taxes (GST)</Typography>
                  <Typography>{inr(o.tax)}</Typography>
                </Box>
                <Box
                  sx={{
                    display: "flex",
                    justifyContent: "space-between",
                    borderTop: `1px solid ${SANMAR.border}`,
                    pt: 1,
                  }}
                >
                  <Typography fontWeight={700}>Total</Typography>
                  <Typography variant="h6" sx={{ color: "primary.main" }}>
                    {inr(o.total)}
                  </Typography>
                </Box>
              </Card>
            </Box>

            <Box>
              <Heading>Order Lines</Heading>
              <Box sx={{ height: Math.min(80 + lines.length * 40, 320) }}>
                <DataGrid
                  rows={lines}
                  density="compact"
                  hideFooter
                  disableRowSelectionOnClick
                  columns={[
                    { field: "product", headerName: "Product", flex: 1.6 },
                    {
                      field: "quantity",
                      headerName: "Qty",
                      width: 80,
                      type: "number",
                    },
                    {
                      field: "received",
                      headerName: "Received",
                      width: 90,
                      type: "number",
                    },
                    {
                      field: "billed",
                      headerName: "Billed",
                      width: 80,
                      type: "number",
                    },
                    {
                      field: "unit_price",
                      headerName: "Unit Price",
                      width: 110,
                      renderCell: (p) => inr(p.row.unit_price),
                    },
                    { field: "taxes", headerName: "Taxes", width: 120 },
                    {
                      field: "subtotal",
                      headerName: "Subtotal",
                      width: 120,
                      renderCell: (p) => inr(p.row.subtotal),
                    },
                    {
                      field: "total",
                      headerName: "Total",
                      width: 120,
                      renderCell: (p) => inr(p.row.total),
                    },
                    {
                      field: "expected_arrival",
                      headerName: "Arrival",
                      width: 120,
                      renderCell: (p) => d(p.row.expected_arrival),
                    },
                  ]}
                />
              </Box>
            </Box>

            <Box>
              <Heading>Receipts</Heading>
              {o.receipts.length === 0 ? (
                <Typography color="text.secondary">
                  No receipts (RFQs get a receipt once confirmed)
                </Typography>
              ) : (
                <Stack
                  direction="row"
                  spacing={2}
                  sx={{ flexWrap: "wrap", gap: 2 }}
                >
                  {o.receipts.map((r) => (
                    <Card key={r.id} sx={{ p: 2, minWidth: 220 }}>
                      <Box
                        sx={{
                          display: "flex",
                          justifyContent: "space-between",
                          gap: 2,
                        }}
                      >
                        <Typography fontWeight={700}>{r.reference}</Typography>
                        <PickStatus value={r.status} />
                      </Box>
                      <Typography variant="body2" color="text.secondary">
                        Scheduled: {d(r.scheduled)}
                      </Typography>
                      <Typography variant="body2" color="text.secondary">
                        Done: {r.done_on ? dt(r.done_on) : "-"}
                      </Typography>
                      {r.backorder_of && (
                        <Typography
                          variant="body2"
                          sx={{ color: "warning.main" }}
                        >
                          Backorder of {r.backorder_of}
                        </Typography>
                      )}
                    </Card>
                  ))}
                </Stack>
              )}
            </Box>

            <Box>
              <Heading>History</Heading>
              <History items={o.history} />
            </Box>
          </Stack>
        )}
      </DialogContent>
    </Dialog>
  );
}
