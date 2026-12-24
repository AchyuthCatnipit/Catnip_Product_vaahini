// Export (CSV / print) shows the same words as the screen, not raw ERP codes.
import { billingLabel, poLabel, receiptLabel } from "../components/Chips";
import { d, dt } from "./format";

const STATUS = {
  state: poLabel,
  po_state: poLabel,
  receipt_status: receiptLabel,
  billing_status: billingLabel,
  invoice_status: billingLabel,
};
const DATETIME = /^\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}/;
const DATE = /^\d{4}-\d{2}-\d{2}$/;
// Planned dates are days, not times (Odoo stores them at 10:00 UTC = 03:30 pm IST)
const DAY_FIELDS = /expected|scheduled|planned|deadline|required|due/i;

export function exportValue(field, value) {
  if (value == null || value === "") return value;
  if (STATUS[field] && typeof value === "string") return STATUS[field](value);
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (Array.isArray(value)) {
    return value
      .map((x) =>
        x && typeof x === "object"
          ? (x.name ?? x.label ?? JSON.stringify(x))
          : x,
      )
      .join(", ");
  }
  if (typeof value === "string" && DATETIME.test(value))
    return DAY_FIELDS.test(field) ? d(value) : dt(value);
  if (typeof value === "string" && DATE.test(value)) return d(value);
  return value;
}

export function withExport(columns = []) {
  return columns.map((col) => {
    // Keep anything that already formats itself, and leave numbers alone (keeps 3,415 style on screen)
    if (
      col.valueFormatter ||
      ["number", "date", "dateTime", "actions"].includes(col.type)
    )
      return col;
    return { ...col, valueFormatter: (value) => exportValue(col.field, value) };
  });
}
