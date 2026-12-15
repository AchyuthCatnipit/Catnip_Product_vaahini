import { useEffect, useRef, useState } from "react";
import {
  Alert,
  Badge,
  Box,
  Button,
  Card,
  Chip,
  CircularProgress,
  Dialog,
  DialogContent,
  DialogTitle,
  IconButton,
  Snackbar,
  Stack,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import NotificationsIcon from "@mui/icons-material/Notifications";
import CloseIcon from "@mui/icons-material/Close";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import api, { errorText } from "../api";
import { SANMAR } from "../theme";
import { inr, num } from "../utils/format";

function ApprovalCard({ item, onDone }) {
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  const decide = async (decision) => {
    if (decision === "reject" && !comment.trim()) {
      setError("Please write a reason before rejecting");
      return;
    }
    setBusy(decision);
    setError("");
    try {
      const r = await api.post(`/approvals/${item.key}/${decision}`, {
        comment,
      });
      setResult({ ...r.data, decision });
      onDone(
        `${item.title}: ${decision === "approve" ? "approved" : "rejected"}${r.data.ok ? "" : " (with errors)"}`,
      );
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy("");
    }
  };

  return (
    <Card sx={{ p: 2.5 }}>
      <Typography variant="h6" sx={{ color: "primary.main" }}>
        {item.title}
      </Typography>
      <Typography variant="body2" color="text.secondary" sx={{ mb: 1.5 }}>
        Workflow {item.workflow} · {item.what}
      </Typography>
      <Box
        component="pre"
        sx={{
          m: 0,
          p: 2,
          bgcolor: "#000",
          color: SANMAR.light,
          border: `1px solid ${SANMAR.border}`,
          borderRadius: 1,
          maxHeight: 320,
          overflow: "auto",
          fontFamily: "Consolas, monospace",
          fontSize: 13,
          whiteSpace: "pre-wrap",
        }}
      >
        {(result ? result.output : item.details) || "-"}
      </Box>
      {error && (
        <Alert severity="error" sx={{ mt: 2 }}>
          {error}
        </Alert>
      )}
      {result ? (
        <Alert severity={result.ok ? "success" : "error"} sx={{ mt: 2 }}>
          {result.ok
            ? `Done - ${result.decision === "approve" ? "approved" : "rejected"}. The bot has updated the ERP.`
            : "The workflow reported an error - see the output above."}
        </Alert>
      ) : (
        <>
          <TextField
            fullWidth
            size="small"
            sx={{ mt: 2 }}
            label="Comment (required to reject)"
            value={comment}
            onChange={(e) => setComment(e.target.value)}
          />
          <Stack
            direction="row"
            spacing={2}
            sx={{ mt: 2, justifyContent: "flex-end" }}
          >
            <Button
              variant="outlined"
              color="error"
              disabled={!!busy}
              onClick={() => decide("reject")}
              startIcon={
                busy === "reject" ? <CircularProgress size={16} /> : null
              }
            >
              Reject
            </Button>
            <Button
              variant="contained"
              disabled={!!busy}
              onClick={() => decide("approve")}
              startIcon={
                busy === "approve" ? <CircularProgress size={16} /> : null
              }
            >
              {busy === "approve" ? "Processing..." : "Approve"}
            </Button>
          </Stack>
        </>
      )}
    </Card>
  );
}

function LowStockCard({ item, onDone }) {
  const [vendorId, setVendorId] = useState(item.vendors[0]?.vendor_id || null);
  const [qty, setQty] = useState(item.suggested_qty);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const name = item.product.replace(/^\[\w+\]\s*/, "");

  const confirm = async () => {
    setBusy(true);
    setError("");
    try {
      const r = await api.post("/lowstock/confirm", {
        product_id: item.product_id,
        vendor_id: vendorId,
        qty: Number(qty),
      });
      setResult(r.data);
      onDone(
        `RFQ ${r.data.rfq} emailed to ${r.data.vendor} for ${item.code} x ${num(r.data.qty)}`,
      );
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card sx={{ p: 2.5, borderColor: "error.main" }}>
      <Box
        sx={{ display: "flex", alignItems: "center", gap: 1, flexWrap: "wrap" }}
      >
        <Chip
          size="small"
          color="error"
          label="LOW STOCK"
          sx={{ fontWeight: 700 }}
        />
        <Typography variant="h6">
          {item.code} · {name}
        </Typography>
      </Box>
      <Typography color="text.secondary" sx={{ mt: 1 }}>
        On hand <b style={{ color: "#f44336" }}>{num(item.on_hand)}</b> ·
        Incoming {num(item.incoming)} · Minimum {num(item.min)} · Maximum{" "}
        {num(item.max)}
      </Typography>

      {item.drafts.length > 0 && (
        <Alert severity="info" variant="outlined" sx={{ mt: 1.5 }}>
          The bot already drafted{" "}
          {item.drafts
            .map((x) => `${x.rfq} for ${x.vendor} (${num(x.qty)})`)
            .join(", ")}
          . Pick the same vendor to send it, or another vendor to replace it.
        </Alert>
      )}

      {result ? (
        <Alert severity="success" icon={<CheckCircleIcon />} sx={{ mt: 2 }}>
          <b>RFQ {result.rfq}</b> emailed to <b>{result.vendor}</b> for{" "}
          {num(result.qty)} units (approx. {inr(result.amount_total)} incl.
          GST).
          {result.replaced.length > 0 && (
            <> Replaced: {result.replaced.join(", ")}.</>
          )}{" "}
          When the vendor replies, the quotation goes through the normal
          approval.
        </Alert>
      ) : (
        <>
          <Typography
            variant="subtitle1"
            sx={{ mt: 2, mb: 1, color: "success.main", fontWeight: 700 }}
          >
            Choose a vendor
          </Typography>
          {item.vendors.length === 0 && (
            <Alert severity="warning">
              No vendor is configured for this product in the ERP.
            </Alert>
          )}
          <Stack spacing={1}>
            {item.vendors.map((v) => {
              const selected = v.vendor_id === vendorId;
              return (
                <Card
                  key={v.vendor_id}
                  onClick={() => setVendorId(v.vendor_id)}
                  sx={{
                    p: 1.5,
                    cursor: "pointer",
                    borderColor: selected ? SANMAR.lime : undefined,
                    bgcolor: selected ? "rgba(164, 255, 26, 0.08)" : undefined,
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
                    <Typography
                      fontWeight={700}
                      sx={{
                        flexGrow: 1,
                        color: selected ? "primary.main" : "text.primary",
                      }}
                    >
                      {selected ? "● " : "○ "}
                      {v.vendor}
                    </Typography>
                    {v.tags.map((t) => (
                      <Chip
                        key={t}
                        size="small"
                        color="success"
                        variant="outlined"
                        label={t}
                      />
                    ))}
                  </Box>
                  <Typography variant="body2" color="text.secondary">
                    {inr(v.price)} / unit · {v.lead_days} days delivery ·
                    estimate {inr(v.price * (Number(qty) || 0))} + GST
                    {v.last_price != null && (
                      <>
                        {" "}
                        · last paid {inr(v.last_price)} ({v.last_po})
                      </>
                    )}
                  </Typography>
                </Card>
              );
            })}
          </Stack>
          {error && (
            <Alert severity="error" sx={{ mt: 2 }}>
              {error}
            </Alert>
          )}
          <Stack
            direction="row"
            spacing={2}
            sx={{ mt: 2, alignItems: "center", justifyContent: "flex-end" }}
          >
            <TextField
              size="small"
              type="number"
              label="Quantity"
              value={qty}
              onChange={(e) => setQty(e.target.value)}
              sx={{ width: 140 }}
              helperText={`Suggested ${num(item.suggested_qty)} (up to max)`}
            />
            <Button
              variant="contained"
              disabled={busy || !vendorId || !(Number(qty) > 0)}
              onClick={confirm}
              startIcon={busy ? <CircularProgress size={16} /> : null}
            >
              {busy ? "Ordering..." : "Confirm order"}
            </Button>
          </Stack>
        </>
      )}
    </Card>
  );
}

export default function ApprovalCenter() {
  const [items, setItems] = useState([]);
  const [low, setLow] = useState([]);
  const [open, setOpen] = useState(false);
  const [toast, setToast] = useState("");
  const seen = useRef(new Set());

  const load = async (refresh = false) => {
    const params = refresh ? { refresh: true } : {};
    const [a, l] = await Promise.allSettled([
      api.get("/approvals", { params }),
      api.get("/lowstock/alerts", { params }),
    ]);
    const pending =
      a.status === "fulfilled" ? a.value.data.filter((x) => x.pending) : [];
    const alerts = l.status === "fulfilled" ? l.value.data : [];
    setItems(pending);
    setLow(alerts);
    const keys = [
      ...pending.map((x) => x.workflow),
      ...alerts.map((x) => `low-${x.code}-${x.on_hand}`),
    ];
    const fresh = keys.filter((k) => !seen.current.has(k));
    if (fresh.length) {
      fresh.forEach((k) => seen.current.add(k));
      setOpen(true);
    }
  };

  useEffect(() => {
    load();
    const t = setInterval(load, 20000);
    return () => clearInterval(t);
  }, []);

  const count = items.length + low.length;
  const done = (msg) => {
    setToast(msg);
    setTimeout(() => load(true), 1500);
  };

  return (
    <>
      <Tooltip
        title={
          count ? `${count} item(s) need your attention` : "Nothing waiting"
        }
      >
        <IconButton
          onClick={() => {
            setOpen(true);
            load(true);
          }}
          sx={{ mr: 2 }}
        >
          <Badge badgeContent={count} color="error">
            <NotificationsIcon
              sx={{
                color: count ? SANMAR.lime : "text.secondary",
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
        maxWidth="md"
        PaperProps={{
          sx: {
            border: `1px solid ${SANMAR.green}`,
            bgcolor: "background.default",
          },
        }}
      >
        <DialogTitle sx={{ display: "flex", alignItems: "center" }}>
          <Typography variant="h5" sx={{ flexGrow: 1 }}>
            Waiting For Your Action
          </Typography>
          <IconButton onClick={() => setOpen(false)}>
            <CloseIcon />
          </IconButton>
        </DialogTitle>
        <DialogContent dividers>
          <Stack spacing={2}>
            {count === 0 && (
              <Typography color="text.secondary">
                Nothing waiting - all clear
              </Typography>
            )}
            {items.map((x) => (
              <ApprovalCard key={x.workflow} item={x} onDone={done} />
            ))}
            {low.map((x) => (
              <LowStockCard
                key={`${x.code}-${x.on_hand}`}
                item={x}
                onDone={done}
              />
            ))}
          </Stack>
        </DialogContent>
      </Dialog>

      <Snackbar
        open={!!toast}
        autoHideDuration={7000}
        onClose={() => setToast("")}
        anchorOrigin={{ vertical: "top", horizontal: "right" }}
      >
        <Alert severity="success" variant="filled" onClose={() => setToast("")}>
          {toast}
        </Alert>
      </Snackbar>
    </>
  );
}
