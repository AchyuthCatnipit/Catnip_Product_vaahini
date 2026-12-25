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
import DataGrid from "../components/AppGrid";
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
    background: "#232323",
    border: `1px solid ${SANMAR.border}`,
    borderRadius: 8,
    fontSize: 12,
  },
};
const axis = { stroke: SANMAR.grey, fontSize: 11, tickLine: false };
const CHART_H = 240;
const ROW_H = 40;
const HEAD_H = 42;
const PAGE = 10;
// Table height that fits its rows exactly (footer only when paging is needed)
const tableH = (n) =>
  HEAD_H + Math.min(Math.max(n, 1), PAGE) * ROW_H + 2 + (n > PAGE ? 52 : 0);
const gridProps = (n) => ({
  density: "compact",
  showToolbar: false,
  disableRowSelectionOnClick: true,
  rowHeight: ROW_H,
  columnHeaderHeight: HEAD_H,
  hideFooter: n <= PAGE,
  pageSizeOptions: [PAGE, 25],
  initialState: { pagination: { paginationModel: { pageSize: PAGE } } },
  sx: { border: 0 },
});

function ChartCard({ title, children }) {
  return (
    <SectionCard title={title}>
      <Box sx={{ height: CHART_H }}>
        <ResponsiveContainer width="100%" height="100%">
          {children}
        </ResponsiveContainer>
      </Box>
    </SectionCard>
  );
}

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
    <Stack spacing={1.5}>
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
        sx={{
          display: "flex",
          gap: 1.5,
          flexWrap: "wrap",
          alignItems: "center",
        }}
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
        <Typography variant="body2" color="text.secondary">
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
          {/* KPI strip */}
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
              label="Total Spend"
              value={inrShort(s.spend)}
              hint="incl. GST"
            />
            <StatTile label="POs Confirmed" value={num(s.pos)} />
            <StatTile label="Vendors Used" value={num(s.vendors)} />
            <StatTile
              label="AI Saved vs Highest"
              value={inrShort(s.saved_vs_highest)}
              tone="good"
              hint={`vs average ${inrShort(s.saved_vs_average)}`}
            />
            <StatTile
              label="Saved %"
              value={`${s.saved_pct}%`}
              tone="good"
              hint="of compared lines"
            />
            <StatTile
              label="Lowest Price Chosen"
              value={`${s.lowest_chosen} / ${s.lines_compared}`}
              hint="AI selections"
            />
          </Box>

          {/* Savings */}
          <SectionCard
            title="AI Supplier Selection - Savings"
            action={
              <Typography variant="caption" color="text.secondary">
                prices excl. GST · click a row to open the PO
              </Typography>
            }
          >
            {data.savings.length === 0 ? (
              <Typography color="text.secondary" sx={{ py: 1 }}>
                No AI comparisons in this period
              </Typography>
            ) : (
              <Box sx={{ height: tableH(data.savings.length) }}>
                <DataGrid
                  rows={data.savings}
                  {...gridProps(data.savings.length)}
                  sx={{
                    border: 0,
                    "& .MuiDataGrid-row": { cursor: "pointer" },
                  }}
                  onRowClick={(p) => navigate(`/purchase/order/${p.row.po_id}`)}
                  columns={[
                    { field: "po", headerName: "PO", width: 90 },
                    {
                      field: "vendor",
                      headerName: "Vendor Chosen",
                      width: 180,
                    },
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
                      width: 125,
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
            )}
          </SectionCard>

          {/* Charts - one row, same height */}
          <Box
            sx={{
              display: "grid",
              gap: 2,
              gridTemplateColumns: {
                xs: "1fr",
                md: "1fr 1fr",
                xl: "1fr 1fr 1fr",
              },
            }}
          >
            <ChartCard title="Spend by Vendor (incl. GST)">
              <BarChart
                data={data.by_vendor}
                layout="vertical"
                margin={{ top: 4, right: 16, left: 0, bottom: 0 }}
              >
                <CartesianGrid
                  stroke={SANMAR.border}
                  strokeDasharray="3 3"
                  horizontal={false}
                />
                <XAxis type="number" {...axis} tickFormatter={inrShort} />
                <YAxis type="category" dataKey="vendor" {...axis} width={150} />
                <Tooltip {...tip} formatter={(v) => [inr(v), "Spend"]} />
                <Bar
                  dataKey="spend"
                  fill={SANMAR.lime}
                  radius={[0, 4, 4, 0]}
                  maxBarSize={26}
                />
              </BarChart>
            </ChartCard>
            <ChartCard title="Top 10 Products (excl. GST)">
              <BarChart
                data={data.by_product.slice(0, 10)}
                layout="vertical"
                margin={{ top: 4, right: 16, left: 0, bottom: 0 }}
              >
                <CartesianGrid
                  stroke={SANMAR.border}
                  strokeDasharray="3 3"
                  horizontal={false}
                />
                <XAxis type="number" {...axis} tickFormatter={inrShort} />
                <YAxis
                  type="category"
                  dataKey="product"
                  {...axis}
                  width={170}
                />
                <Tooltip {...tip} formatter={(v) => [inr(v), "Spend"]} />
                <Bar
                  dataKey="spend"
                  fill={SANMAR.green}
                  radius={[0, 4, 4, 0]}
                  maxBarSize={22}
                />
              </BarChart>
            </ChartCard>
            <ChartCard title="Spend by Month (incl. GST)">
              <BarChart
                data={data.by_month}
                margin={{ top: 8, right: 16, left: 0, bottom: 0 }}
              >
                <CartesianGrid
                  stroke={SANMAR.border}
                  strokeDasharray="3 3"
                  vertical={false}
                />
                <XAxis dataKey="month" {...axis} />
                <YAxis {...axis} tickFormatter={inrShort} width={64} />
                <Tooltip {...tip} formatter={(v) => [inr(v), "Spend"]} />
                <Bar
                  dataKey="spend"
                  fill={SANMAR.lime}
                  radius={[4, 4, 0, 0]}
                  maxBarSize={56}
                />
              </BarChart>
            </ChartCard>
          </Box>

          {/* Automation - compact tile strip */}
          <SectionCard title="Automation">
            <Box
              sx={{
                display: "grid",
                gap: 1.5,
                gridTemplateColumns: "repeat(auto-fill, minmax(165px, 1fr))",
              }}
            >
              <StatTile
                label="Purchase Requests"
                value={num(a.requests_submitted)}
                hint={`${a.request_batches} batch(es)`}
              />
              <StatTile label="RFQs by Bots" value={num(a.rfqs_created)} />
              <StatTile
                label="Quotes Read by AI"
                value={num(a.quotes_read_by_ai)}
                tone="good"
              />
              <StatTile
                label="POs Confirmed"
                value={num(a.pos_confirmed)}
                tone="good"
              />
              <StatTile
                label="Challans Uploaded"
                value={num(a.challans_uploaded)}
              />
              <StatTile label="Goods Receipts" value={num(a.receipts_done)} />
              <StatTile
                label="Bot Runs"
                value={`${a.bot_runs_done} / ${a.bot_runs_failed}`}
                tone={a.bot_runs_failed ? "warn" : "good"}
                hint="done / failed"
              />
              <StatTile
                label="Avg RFQ → PO"
                value={
                  a.avg_hours_rfq_to_po != null
                    ? `${a.avg_hours_rfq_to_po} h`
                    : "-"
                }
              />
            </Box>
          </SectionCard>

          {/* Supplier performance */}
          <SectionCard title="Supplier Delivery Performance">
            {data.suppliers.length === 0 ? (
              <Typography color="text.secondary" sx={{ py: 1 }}>
                No deliveries in this period
              </Typography>
            ) : (
              <Box sx={{ height: tableH(data.suppliers.length) }}>
                <DataGrid
                  rows={data.suppliers}
                  {...gridProps(data.suppliers.length)}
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
            )}
          </SectionCard>
        </>
      )}
    </Stack>
  );
}
