import { Chip } from "@mui/material";

const PO = {
  draft: ["RFQ", "default", "outlined"],
  sent: ["RFQ Sent", "primary", "outlined"],
  "to approve": ["To Approve", "warning", "filled"],
  purchase: ["Purchase Order", "success", "filled"],
  done: ["Locked", "success", "outlined"],
  cancel: ["Cancelled", "error", "outlined"],
};
const RECEIPT = {
  pending: ["Not Received", "warning"],
  partial: ["Partially Received", "warning"],
  full: ["Fully Received", "success"],
};
const BILLING = {
  no: "Nothing to Bill",
  "to invoice": "To Bill",
  invoiced: "Fully Billed",
};
export const poLabel = (v) => (PO[v] ? PO[v][0] : v || "-");
export const receiptLabel = (v) => (RECEIPT[v] ? RECEIPT[v][0] : v || "-");

export function PoStatus({ state }) {
  const [label, color, variant] = PO[state] || [state, "default", "outlined"];
  return (
    <Chip
      size="small"
      label={label}
      color={color}
      variant={variant}
      sx={{ fontWeight: 600 }}
    />
  );
}

export function ReceiptStatus({ value }) {
  if (!value) return "-";
  const [label, color] = RECEIPT[value] || [value, "default"];
  return <Chip size="small" label={label} color={color} variant="outlined" />;
}

export const billingLabel = (v) => BILLING[v] || v || "-";

export function PickStatus({ value }) {
  const color =
    {
      Done: "success",
      Ready: "primary",
      Waiting: "warning",
      Cancelled: "error",
    }[value] || "default";
  return <Chip size="small" label={value} color={color} variant="outlined" />;
}
