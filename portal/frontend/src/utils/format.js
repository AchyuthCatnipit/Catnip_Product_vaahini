// Odoo sends UTC times like "2026-12-14 11:16:27" - show them in local (IST) time
const toDate = (s) => {
  if (!s) return null;
  if (s.includes("T")) return new Date(s); // bot times (ISO)
  return new Date(s.length > 10 ? s.replace(" ", "T") + "Z" : s); // Odoo UTC "YYYY-MM-DD HH:MM:SS"
};

export const inr = (v) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(v || 0);

export const num = (v) => new Intl.NumberFormat("en-IN").format(v ?? 0);

export const dt = (s) =>
  s
    ? toDate(s).toLocaleString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "-";

export const d = (s) =>
  s
    ? toDate(s).toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
      })
    : "-";
// Short Indian format for tiles: 3,78,150 -> ₹3.78 L, 1,25,00,000 -> ₹1.25 Cr
export const inrShort = (v) => {
  const n = v || 0
  if (n >= 1e7) return `₹${(n / 1e7).toFixed(2)} Cr`
  if (n >= 1e5) return `₹${(n / 1e5).toFixed(2)} L`
  if (n >= 1e3) return `₹${(n / 1e3).toFixed(1)} K`
  return `₹${n.toFixed(0)}`
}