import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Stack,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from "@mui/material";
import DownloadIcon from "@mui/icons-material/Download";
import PictureAsPdfIcon from "@mui/icons-material/PictureAsPdf";
import { DataGrid } from "@mui/x-data-grid";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import api, { errorText } from "../api";
import { SANMAR } from "../theme";
import PageHeader from "../components/PageHeader";
import { SectionCard, StatTile } from "../components/Section";
import { inr, inrShort, num } from "../utils/format";

const iso = (d) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const PRESETS = {
  month: "This month",
  30: "Last 30 days",
  quarter: "Last 3 months",
  year: "This year",
  custom: "Custom",
};
function presetRange(p) {
  const t = new Date();
  const s = new Date(t);
  if (p === "month") s.setDate(1);
  if (p === "30") s.setDate(t.getDate() - 29);
  if (p === "quarter") s.setMonth(t.getMonth() - 2, 1);
  if (p === "year") s.setMonth(0, 1);
  return { date_from: iso(s), date_to: iso(t) };
}
const CAL_ICON =
  "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><path fill='%235FD34A' d='M19 4h-1V2h-2v2H8V2H6v2H5c-1.11 0-2 .9-2 2v14c0 1.1.89 2 2 2h14c1.1 0 2-.9 2-2V6c0-1.1-.9-2-2-2zm0 16H5V10h14v10zm0-12H5V6h14v2zM7 12h5v5H7z'/></svg>\")";
const dateSx = {
  "& input": { colorScheme: "dark" },
  "& input::-webkit-calendar-picker-indicator": {
    backgroundImage: CAL_ICON,
    backgroundSize: "22px 22px",
    width: 22,
    height: 22,
    cursor: "pointer",
    filter: "none",
    opacity: 1,
  },
};
const tip = {
  contentStyle: {
    background: SANMAR.dark,
    border: `1px solid ${SANMAR.border}`,
  },
};
const gridH = (n, max = 420) => Math.min(130 + Math.max(n, 1) * 40, max);

export default function ReportsPage() {
  const navigate = useNavigate();
  const [preset, setPreset] = useState("month");
  const [range, setRange] = useState(presetRange("month"));
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  const load = useCallback(async () => {
    setError("");
    try {
      setData((await api.get("/reports", { params: range })).data);
    } catch (e) {
      setError(errorText(e));
    }
  }, [range]);
  useEffect(() => {
    setData(null);
    load();
  }, [load]);

  const pick = (p) => {
    if (!p) return;
    setPreset(p);
    if (p !== "custom") setRange(presetRange(p));
  };

  const download = async (kind) => {
    setBusy(kind);
    try {
      const r = await api.get(`/reports/${kind}`, {
        params: range,
        responseType: "blob",
      });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(r.data);
      a.download = `VAAHINI-report-${range.date_from}-to-${range.date_to}.${kind === "excel" ? "xlsx" : "pdf"}`;
      a.click();
      URL.revokeObjectURL(a.href);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy("");
    }
  };

  const s = data?.summary;
  const a = data?.automation;

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Reports"
        subtitle="AI savings, spend and supplier performance - download for your manager"
        onRefresh={load}
        actions={
          <Stack direction="row" spacing={1}>
            <Button
              variant="outlined"
              disabled={!data || !!busy}
              onClick={() => download("excel")}
              startIcon={
                busy === "excel" ? (
                  <CircularProgress size={16} />
                ) : (
                  <DownloadIcon />
                )
              }
            >
              Excel
            </Button>
            <Button
              variant="contained"
              disabled={!data || !!busy}
              onClick={() => download("pdf")}
              startIcon={
                busy === "pdf" ? (
                  <CircularProgress size={16} />
                ) : (
                  <PictureAsPdfIcon />
                )
              }
            >
              PDF report
            </Button>
          </Stack>
        }
      />

      <Box
        sx={{ display: "flex", gap: 2, flexWrap: "wrap", alignItems: "center" }}
      >
        <ToggleButtonGroup
          exclusive
          size="small"
          color="primary"
          value={preset}
          onChange={(_, v) => pick(v)}
        >
          {Object.entries(PRESETS).map(([k, v]) => (
            <ToggleButton key={k} value={k}>
              {v}
            </ToggleButton>
          ))}
        </ToggleButtonGroup>
        {preset === "custom" && (
          <>
            <TextField
              size="small"
              type="date"
              label="From"
              value={range.date_from}
              sx={dateSx}
              slotProps={{ inputLabel: { shrink: true } }}
              onChange={(e) =>
                setRange({ ...range, date_from: e.target.value })
              }
            />
            <TextField
              size="small"
              type="date"
              label="To"
              value={range.date_to}
              sx={dateSx}
              slotProps={{ inputLabel: { shrink: true } }}
              onChange={(e) => setRange({ ...range, date_to: e.target.value })}
            />
          </>
        )}
        <Typography color="text.secondary">
          {range.date_from} to {range.date_to}
        </Typography>
      </Box>

      {error && <Alert severity="error">{error}</Alert>}
      {!data && !error && (
        <Box sx={{ display: "flex", justifyContent: "center", py: 8 }}>
          <CircularProgress />
        </Box>
      )}

      {data && (
        <>
          <Box
            sx={{
              display: "grid",
              gap: 2,
              gridTemplateColumns: {
                xs: "repeat(2, 1fr)",
                md: "repeat(3, 1fr)",
                xl: "repeat(6, 1fr)",
              },
            }}
          >
            <StatTile label="Total Spend" value={inrShort(s.spend)} />
            <StatTile label="POs Confirmed" value={num(s.pos)} />
            <StatTile label="Vendors Used" value={num(s.vendors)} />
            <StatTile
              label="AI Saved vs Highest"
              value={inrShort(s.saved_vs_highest)}
              tone="good"
            />
            <StatTile label="Saved %" value={`${s.saved_pct}%`} tone="good" />
            <StatTile
              label="Lowest Price Chosen"
              value={`${s.lowest_chosen} / ${s.lines_compared}`}
            />
          </Box>

          <SectionCard title="AI Supplier Selection - Savings">
            <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
              Chosen quote vs the other vendors' quotes for the same request
              (prices excl. GST). "Not lowest" means the AI picked a slightly
              dearer vendor for another reason, such as faster delivery. Click a
              row to open the PO.
            </Typography>
            <Box sx={{ height: gridH(data.savings.length) }}>
              <DataGrid
                rows={data.savings}
                density="compact"
                disableRowSelectionOnClick
                sx={{ "& .MuiDataGrid-row": { cursor: "pointer" } }}
                onRowClick={(p) => navigate(`/purchase/order/${p.row.po_id}`)}
                columns={[
                  { field: "po", headerName: "PO", width: 90 },
                  { field: "vendor", headerName: "Vendor Chosen", width: 180 },
                  {
                    field: "product",
                    headerName: "Product",
                    flex: 1,
                    minWidth: 200,
                  },
                  {
                    field: "qty",
                    headerName: "Qty",
                    width: 70,
                    type: "number",
                  },
                  {
                    field: "chosen",
                    headerName: "Chosen",
                    width: 100,
                    type: "number",
                    renderCell: (p) => inr(p.row.chosen),
                  },
                  {
                    field: "others",
                    headerName: "Other Quotes",
                    flex: 1,
                    minWidth: 220,
                  },
                  {
                    field: "saved_vs_highest",
                    headerName: "Saved",
                    width: 110,
                    type: "number",
                    renderCell: (p) => inr(p.row.saved_vs_highest),
                  },
                  {
                    field: "lowest",
                    headerName: "",
                    width: 130,
                    valueGetter: (v) => (v ? "Lowest price" : "Not lowest"),
                    renderCell: (p) => (
                      <Chip
                        size="small"
                        variant="outlined"
                        color={p.row.lowest ? "success" : "warning"}
                        label={p.row.lowest ? "Lowest price" : "Not lowest"}
                      />
                    ),
                  },
                ]}
              />
            </Box>
          </SectionCard>

          <Box
            sx={{
              display: "grid",
              gap: 2,
              gridTemplateColumns: { xs: "1fr", lg: "1fr 1fr" },
            }}
          >
            <SectionCard title="Spend by Vendor (incl. GST)">
              <Box sx={{ height: 300 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={data.by_vendor}
                    layout="vertical"
                    margin={{ left: 20, right: 20 }}
                  >
                    <CartesianGrid stroke="rgba(255,255,255,0.06)" />
                    <XAxis
                      type="number"
                      stroke={SANMAR.grey}
                      tickFormatter={inrShort}
                    />
                    <YAxis
                      type="category"
                      dataKey="vendor"
                      stroke={SANMAR.grey}
                      width={170}
                    />
                    <Tooltip {...tip} formatter={(v) => [inr(v), "Spend"]} />
                    <Bar
                      dataKey="spend"
                      fill={SANMAR.lime}
                      radius={[0, 4, 4, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </Box>
            </SectionCard>
            <SectionCard title="Top 10 Products by Spend (excl. GST)">
              <Box sx={{ height: 300 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={data.by_product.slice(0, 10)}
                    layout="vertical"
                    margin={{ left: 20, right: 20 }}
                  >
                    <CartesianGrid stroke="rgba(255,255,255,0.06)" />
                    <XAxis
                      type="number"
                      stroke={SANMAR.grey}
                      tickFormatter={inrShort}
                    />
                    <YAxis
                      type="category"
                      dataKey="product"
                      stroke={SANMAR.grey}
                      width={200}
                      tick={{ fontSize: 12 }}
                    />
                    <Tooltip {...tip} formatter={(v) => [inr(v), "Spend"]} />
                    <Bar
                      dataKey="spend"
                      fill={SANMAR.green}
                      radius={[0, 4, 4, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </Box>
            </SectionCard>
          </Box>

          <Box
            sx={{
              display: "grid",
              gap: 2,
              gridTemplateColumns: { xs: "1fr", lg: "1fr 1fr" },
            }}
          >
            <SectionCard title="Spend by Month (incl. GST)">
              <Box sx={{ height: 260 }}>
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.by_month}>
                    <CartesianGrid stroke="rgba(255,255,255,0.06)" />
                    <XAxis dataKey="month" stroke={SANMAR.grey} />
                    <YAxis stroke={SANMAR.grey} tickFormatter={inrShort} />
                    <Tooltip {...tip} formatter={(v) => [inr(v), "Spend"]} />
                    <Bar
                      dataKey="spend"
                      fill={SANMAR.lime}
                      radius={[4, 4, 0, 0]}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </Box>
            </SectionCard>
            <SectionCard title="Automation">
              <Box
                sx={{
                  display: "grid",
                  gap: 1.5,
                  gridTemplateColumns: "repeat(2, 1fr)",
                }}
              >
                {[
                  ["Purchase requests", a.requests_submitted],
                  ["RFQs created by bots", a.rfqs_created],
                  ["Quotations read by AI", a.quotes_read_by_ai],
                  ["POs confirmed", a.pos_confirmed],
                  ["Challans uploaded", a.challans_uploaded],
                  ["Goods receipts", a.receipts_done],
                  [
                    "Bot runs done / failed",
                    `${a.bot_runs_done} / ${a.bot_runs_failed}`,
                  ],
                  [
                    "Avg time RFQ → PO",
                    a.avg_hours_rfq_to_po != null
                      ? `${a.avg_hours_rfq_to_po} h`
                      : "-",
                  ],
                ].map(([k, v]) => (
                  <Box
                    key={k}
                    sx={{
                      p: 1.5,
                      border: 1,
                      borderColor: "divider",
                      borderRadius: 1,
                    }}
                  >
                    <Typography variant="body2" color="text.secondary">
                      {k}
                    </Typography>
                    <Typography variant="h6" sx={{ fontWeight: 700 }}>
                      {v}
                    </Typography>
                  </Box>
                ))}
              </Box>
            </SectionCard>
          </Box>

          <SectionCard title="Supplier Delivery Performance">
            <Box sx={{ height: gridH(data.suppliers.length, 380) }}>
              <DataGrid
                rows={data.suppliers}
                density="compact"
                hideFooter
                disableRowSelectionOnClick
                columns={[
                  {
                    field: "vendor",
                    headerName: "Vendor",
                    flex: 1,
                    minWidth: 200,
                  },
                  {
                    field: "receipts",
                    headerName: "Receipts",
                    width: 100,
                    type: "number",
                  },
                  {
                    field: "on_time_pct",
                    headerName: "On Time",
                    width: 110,
                    type: "number",
                    renderCell: (p) =>
                      p.row.on_time_pct == null ? (
                        "-"
                      ) : (
                        <Chip
                          size="small"
                          variant="outlined"
                          label={`${p.row.on_time_pct}%`}
                          color={
                            p.row.on_time_pct >= 90
                              ? "success"
                              : p.row.on_time_pct >= 70
                                ? "warning"
                                : "error"
                          }
                        />
                      ),
                  },
                  {
                    field: "avg_late_days",
                    headerName: "Avg Days Late",
                    width: 130,
                    type: "number",
                  },
                  {
                    field: "late_open",
                    headerName: "Late Open POs",
                    width: 130,
                    type: "number",
                  },
                ]}
              />
            </Box>
          </SectionCard>
        </>
      )}
    </Stack>
  );
}
