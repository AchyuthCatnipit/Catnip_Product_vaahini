import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  Alert,
  Box,
  Card,
  Chip,
  LinearProgress,
  Stack,
  Tab,
  Tabs,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from "@mui/material";
import DataGrid from "../components/AppGrid";
import api, { errorText } from "../api";
import { SANMAR } from "../theme";
import { StatTile } from "../components/Section";
import { PickStatus } from "../components/Chips";
import ReceiptDialog from "../components/ReceiptDialog";
import { d, dt, inr, inrShort, num } from "../utils/format";
import PageHeader from "../components/PageHeader";
import { UploadChallanButton } from "../components/ChallanUpload";
import { useAuth } from "../auth/AuthContext";
import { can } from "../auth/permissions";

const TABS = [
  { key: "stock", label: "Stock Levels" },
  { key: "receipts", label: "Receipts" },
  { key: "late", label: "Late Deliveries" },
  { key: "challans", label: "Challans" },
];

const ISSUE_COLOR = {
  SHORT: "warning",
  EXCESS: "warning",
  "WRONG PRODUCT": "error",
};
const CHALLAN_COLOR = {
  received: "success",
  matched: "primary",
  extracted: "default",
  collected: "default",
  exception: "warning",
  manual_review: "warning",
  duplicate: "error",
  rejected: "error",
};

const STOCK_COLUMNS = [
  { field: "code", headerName: "Code", width: 80 },
  {
    field: "product",
    headerName: "Product",
    flex: 1.5,
    minWidth: 220,
    valueGetter: (v) => v.replace(/^\[\w+\]\s*/, ""),
  },
  {
    field: "on_hand",
    headerName: "On Hand",
    width: 100,
    type: "number",
    renderCell: (p) => num(p.row.on_hand),
  },
  {
    field: "incoming",
    headerName: "Incoming",
    width: 100,
    type: "number",
    renderCell: (p) => num(p.row.incoming),
  },
  {
    field: "forecast",
    headerName: "Forecast",
    width: 100,
    type: "number",
    renderCell: (p) => num(p.row.forecast),
  },
  { field: "min", headerName: "Min", width: 80, type: "number" },
  { field: "max", headerName: "Max", width: 80, type: "number" },
  {
    field: "level",
    headerName: "Level (vs Max)",
    width: 160,
    sortable: false,
    renderCell: (p) => {
      const pct = p.row.max
        ? Math.min((p.row.on_hand / p.row.max) * 100, 100)
        : 0;
      return (
        <Box
          sx={{
            width: "100%",
            display: "flex",
            alignItems: "center",
            height: "100%",
          }}
        >
          <LinearProgress
            variant="determinate"
            value={pct}
            color={p.row.status === "LOW" ? "error" : "primary"}
            sx={{ width: "100%", height: 8, borderRadius: 4 }}
          />
        </Box>
      );
    },
  },
  {
    field: "unit_cost",
    headerName: "Unit Cost",
    width: 110,
    renderCell: (p) => inr(p.row.unit_cost),
  },
  {
    field: "stock_value",
    headerName: "Stock Value",
    width: 130,
    renderCell: (p) => inr(p.row.stock_value),
  },
  {
    field: "status",
    headerName: "Status",
    width: 100,
    renderCell: (p) => (
      <Chip
        size="small"
        label={p.row.status}
        color={p.row.status === "LOW" ? "error" : "success"}
        variant={p.row.status === "LOW" ? "filled" : "outlined"}
        sx={{ fontWeight: 700 }}
      />
    ),
  },
];

const RECEIPT_COLUMNS = [
  { field: "reference", headerName: "Reference", width: 150 },
  { field: "po", headerName: "PO", width: 90 },
  { field: "vendor", headerName: "Vendor", flex: 1.3, minWidth: 190 },
  {
    field: "scheduled",
    headerName: "Scheduled",
    width: 130,
    renderCell: (p) => d(p.row.scheduled),
  },
  {
    field: "done_on",
    headerName: "Done On",
    width: 170,
    renderCell: (p) => (p.row.done_on ? dt(p.row.done_on) : "-"),
  },
  {
    field: "backorder_of",
    headerName: "Backorder Of",
    width: 150,
    renderCell: (p) =>
      p.row.backorder_of ? (
        <Typography sx={{ color: "warning.main" }}>
          {p.row.backorder_of}
        </Typography>
      ) : (
        "-"
      ),
  },
  {
    field: "status",
    headerName: "Status",
    width: 110,
    renderCell: (p) => <PickStatus value={p.row.status} />,
  },
];

const LATE_COLUMNS = [
  { field: "po", headerName: "PO", width: 90 },
  { field: "vendor", headerName: "Vendor", flex: 1.3, minWidth: 190 },
  { field: "reference", headerName: "Receipt", width: 150 },
  {
    field: "scheduled",
    headerName: "Was Due",
    width: 130,
    renderCell: (p) => d(p.row.scheduled),
  },
  {
    field: "days_late",
    headerName: "Days Late",
    width: 110,
    type: "number",
    renderCell: (p) => (
      <Typography
        fontWeight={700}
        sx={{ color: p.row.days_late >= 7 ? "error.main" : "warning.main" }}
      >
        {p.row.days_late}
      </Typography>
    ),
  },
  {
    field: "action",
    headerName: "Bot Action",
    width: 200,
    sortable: false,
    renderCell: (p) =>
      p.row.days_late >= 7 ? (
        <Chip size="small" color="error" label="Escalated to manager" />
      ) : (
        <Chip
          size="small"
          color="warning"
          variant="outlined"
          label="Reminder sent to vendor"
        />
      ),
  },
  {
    field: "backorder_of",
    headerName: "Backorder Of",
    width: 150,
    renderCell: (p) => p.row.backorder_of || "-",
  },
];

const CHALLAN_COLUMNS = [
  {
    field: "received",
    headerName: "Received",
    width: 170,
    renderCell: (p) => dt(p.row.received),
  },
  { field: "challan_no", headerName: "Challan No", width: 160 },
  { field: "vendor", headerName: "Vendor", flex: 1.2, minWidth: 180 },
  { field: "po", headerName: "PO", width: 90 },
  {
    field: "source",
    headerName: "Source",
    width: 120,
    renderCell: (p) => (
      <Chip size="small" variant="outlined" label={p.row.source} />
    ),
  },
  {
    field: "issues",
    headerName: "AI Check Result",
    flex: 1.2,
    minWidth: 220,
    sortable: false,
    renderCell: (p) => (
      <Stack
        direction="row"
        spacing={0.5}
        sx={{ alignItems: "center", height: "100%" }}
      >
        {p.row.issues.length === 0 ? (
          <Chip
            size="small"
            color="success"
            variant="outlined"
            label="MATCHED"
          />
        ) : (
          p.row.issues.map((i) => (
            <Chip
              key={i}
              size="small"
              color={ISSUE_COLOR[i] || "error"}
              label={i.length > 22 ? "DUPLICATE" : i}
            />
          ))
        )}
      </Stack>
    ),
  },
  {
    field: "status",
    headerName: "Status",
    width: 120,
    renderCell: (p) => (
      <Chip
        size="small"
        color={CHALLAN_COLOR[p.row.status] || "default"}
        label={p.row.status}
        sx={{ textTransform: "capitalize" }}
      />
    ),
  },
  {
    field: "receipt",
    headerName: "Receipt",
    width: 150,
    renderCell: (p) => p.row.receipt || "-",
  },
  {
    field: "backorder",
    headerName: "Backorder",
    width: 150,
    renderCell: (p) =>
      p.row.backorder && p.row.backorder !== "-" ? (
        <Typography sx={{ color: "warning.main" }}>
          {p.row.backorder}
        </Typography>
      ) : (
        "-"
      ),
  },
];

const grid = { "& .MuiDataGrid-row": { cursor: "pointer" } };

export default function InventoryPage() {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const tab = params.get("tab") || "stock";
  const [data, setData] = useState({
    stock: [],
    open: [],
    done: [],
    late: [],
    challans: { by_status: {}, documents: [] },
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [receiptView, setReceiptView] = useState("open");
  const [openId, setOpenId] = useState(null);

  const load = async () => {
    try {
      const [stock, open, done, late, challans] = await Promise.all([
        api.get("/inventory/stock"),
        api.get("/inventory/receipts", { params: { state: "open" } }),
        api.get("/inventory/receipts", { params: { state: "done" } }),
        api.get("/inventory/receipts", { params: { state: "late" } }),
        api.get("/inventory/challans"),
      ]);
      setData({
        stock: stock.data,
        open: open.data,
        done: done.data,
        late: late.data,
        challans: challans.data,
      });
      setError("");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
    const t = setInterval(load, 60000);
    return () => clearInterval(t);
  }, []);

  const low = data.stock.filter((s) => s.status === "LOW");
  const value = data.stock.reduce((s, x) => s + x.stock_value, 0);
  const docs = data.challans.documents.map((c, i) => ({ id: i, ...c }));
  const exceptions = docs.filter((c) => c.issues.length > 0).length;
  const refToId = Object.fromEntries(
    [...data.open, ...data.done].map((r) => [r.reference, r.id]),
  );
  const go = (t) => setParams({ tab: t });

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Inventory"
        subtitle="Stock, goods receipts, late deliveries and delivery challans - live from the ERP"
        onRefresh={load}
        actions={can(user, "challan.upload") ? <UploadChallanButton /> : null}
      />

      <Box
        sx={{
          display: "grid",
          gap: 2,
          gridTemplateColumns: {
            xs: "repeat(2, 1fr)",
            md: "repeat(3, 1fr)",
            lg: "repeat(6, 1fr)",
          },
        }}
      >
        <StatTile
          label="Products"
          value={data.stock.length}
          onClick={() => go("stock")}
        />
        <StatTile
          label="Low Stock"
          value={low.length}
          tone={low.length ? "danger" : "good"}
          onClick={() => go("stock")}
        />
        <StatTile
          label="Stock Value"
          value={inrShort(value)}
          onClick={() => go("stock")}
        />
        <StatTile
          label="Open Receipts"
          value={data.open.length}
          onClick={() => {
            setReceiptView("open");
            go("receipts");
          }}
        />
        <StatTile
          label="Late Deliveries"
          value={data.late.length}
          tone={data.late.length ? "warn" : "good"}
          onClick={() => go("late")}
        />
        <StatTile
          label="Challan Exceptions"
          value={exceptions}
          tone={exceptions ? "warn" : "good"}
          onClick={() => go("challans")}
        />
      </Box>

      {low.length > 0 && (
        <Alert severity="error" variant="outlined">
          <b>Low stock:</b>{" "}
          {low
            .map(
              (s) =>
                `${s.code} ${s.product.replace(/^\[\w+\]\s*/, "")} - ${num(s.on_hand)} on hand (min ${num(s.min)})`,
            )
            .join(" · ")}
        </Alert>
      )}

      <Card sx={{ px: 1 }}>
        <Tabs
          value={tab}
          onChange={(_, v) => go(v)}
          variant="scrollable"
          textColor="primary"
          indicatorColor="primary"
        >
          {TABS.map((t) => (
            <Tab
              key={t.key}
              value={t.key}
              label={t.label}
              sx={{ fontWeight: 700, fontSize: "1rem" }}
            />
          ))}
        </Tabs>
      </Card>

      {error && <Alert severity="error">{error}</Alert>}

      {tab === "stock" && (
        <Box sx={{ height: 520 }}>
          <DataGrid
            rows={data.stock}
            columns={STOCK_COLUMNS}
            loading={loading}
            getRowId={(r) => r.product_id}
            onRowClick={(p) =>
              navigate(`/inventory/product/${p.row.product_id}`)
            }
            sx={{
              "& .low": { bgcolor: "rgba(244, 67, 54, 0.08)" },
              "& .MuiDataGrid-row": { cursor: "pointer" },
            }}
            disableRowSelectionOnClick
            hideFooter
            getRowClassName={(p) => (p.row.status === "LOW" ? "low" : "")}
          />
        </Box>
      )}

      {tab === "receipts" && (
        <>
          <ToggleButtonGroup
            exclusive
            size="small"
            color="primary"
            value={receiptView}
            onChange={(_, v) => v && setReceiptView(v)}
          >
            <ToggleButton value="open">
              Waiting / Ready ({data.open.length})
            </ToggleButton>
            <ToggleButton value="done">Done ({data.done.length})</ToggleButton>
          </ToggleButtonGroup>
          <Box sx={{ height: 560 }}>
            <DataGrid
              rows={receiptView === "open" ? data.open : data.done}
              columns={RECEIPT_COLUMNS}
              loading={loading}
              disableRowSelectionOnClick
              onRowClick={(p) => setOpenId(p.row.id)}
              sx={grid}
              initialState={{
                sorting: { sortModel: [{ field: "scheduled", sort: "desc" }] },
              }}
            />
          </Box>
        </>
      )}

      {tab === "late" && (
        <>
          <Typography color="text.secondary">
            The follow-up bot emails the vendor once a day for each late
            delivery and escalates to the Procurement Manager after 7 days.
          </Typography>
          <Box sx={{ height: 520 }}>
            <DataGrid
              rows={data.late}
              columns={LATE_COLUMNS}
              loading={loading}
              disableRowSelectionOnClick
              onRowClick={(p) => setOpenId(p.row.id)}
              sx={grid}
              initialState={{
                sorting: { sortModel: [{ field: "days_late", sort: "desc" }] },
              }}
            />
          </Box>
        </>
      )}

      {tab === "challans" && (
        <>
          <Stack direction="row" spacing={1} sx={{ flexWrap: "wrap", gap: 1 }}>
            {Object.entries(data.challans.by_status).map(([k, v]) => (
              <Chip
                key={k}
                color={CHALLAN_COLOR[k] || "default"}
                variant="outlined"
                label={`${k}: ${v}`}
                sx={{ textTransform: "capitalize", fontWeight: 700 }}
              />
            ))}
          </Stack>
          <Box sx={{ height: 520 }}>
            <DataGrid
              rows={docs}
              columns={CHALLAN_COLUMNS}
              loading={loading}
              disableRowSelectionOnClick
              onRowClick={(p) =>
                refToId[p.row.receipt] && setOpenId(refToId[p.row.receipt])
              }
              sx={grid}
            />
          </Box>
          <Typography variant="body2" sx={{ color: SANMAR.grey }}>
            Click a received challan to open its goods receipt and attached
            document.
          </Typography>
        </>
      )}

      <ReceiptDialog id={openId} onClose={() => setOpenId(null)} />
    </Stack>
  );
}
