import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Alert, Box, Chip, Stack, Typography } from "@mui/material";
import DataGrid from "../components/AppGrid";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import api, { errorText } from "../api";
import { SANMAR } from "../theme";
import { SectionCard, StatTile } from "../components/Section";
import PageHeader from "../components/PageHeader";
import { CardsSkeleton } from "../components/EmptyState";
import PeriodBar, { periodParams } from "../components/PeriodBar";

const SHOW_AI_AND_BOTS = false; // turn on when use cases are integrated

const inr = (v) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(v || 0);
const num = (v) => new Intl.NumberFormat("en-IN").format(v || 0);
const axis = { stroke: SANMAR.grey, fontSize: 11, tickLine: false };
const tip = {
  contentStyle: {
    background: "#232323",
    border: `1px solid ${SANMAR.border}`,
    borderRadius: 8,
    fontSize: 12,
  },
  labelStyle: { color: SANMAR.light },
  itemStyle: { color: SANMAR.light },
};
const legend = { wrapperStyle: { fontSize: 12, paddingTop: 4 }, iconSize: 10 };

const CHALLAN_COLOUR = (status) =>
  status === "received" || status === "matched"
    ? "success"
    : [
          "exception",
          "manual_review",
          "extraction_failed",
          "receipt_error",
        ].includes(status)
      ? "warning"
      : "default";

function ChartCard({ title, height = 230, children }) {
  return (
    <SectionCard title={title}>
      <Box sx={{ height }}>
        <ResponsiveContainer width="100%" height="100%">
          {children}
        </ResponsiveContainer>
      </Box>
    </SectionCard>
  );
}

function TableCard({ title, rows, columns, empty, onRowClick }) {
  const paged = rows.length > 6;
  const height = paged ? 300 : 42 + Math.max(rows.length, 1) * 38 + 2;
  return (
    <SectionCard
      title={title}
      action={
        rows.length > 0 && (
          <Chip size="small" variant="outlined" label={rows.length} />
        )
      }
    >
      {rows.length === 0 ? (
        <Typography color="text.secondary" sx={{ py: 2, textAlign: "center" }}>
          {empty}
        </Typography>
      ) : (
        <Box sx={{ height }}>
          <DataGrid
            rows={rows}
            columns={columns}
            density="compact"
            showToolbar={false}
            hideFooter={!paged}
            disableRowSelectionOnClick
            onRowClick={onRowClick}
            columnHeaderHeight={40}
            rowHeight={38}
            pageSizeOptions={[6, 12]}
            initialState={{ pagination: { paginationModel: { pageSize: 6 } } }}
            sx={{ border: 0, "& .MuiDataGrid-row": { cursor: "pointer" } }}
          />
        </Box>
      )}
    </SectionCard>
  );
}

export default function DashboardPage() {
  const nav = useNavigate();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [period, setPeriod] = useState({ key: "all" });

  const load = useCallback(async () => {
    try {
      const res = await api.get("/dashboard", { params: periodParams(period) });
      setData(res.data);
      setError("");
    } catch (e) {
      setError(errorText(e));
    }
  }, [period]);

  useEffect(() => {
    load();
    const timer = setInterval(load, 60000);
    return () => clearInterval(timer);
  }, [load]);

  if (!data) return <CardsSkeleton />;

  const p = data.purchase;
  const inv = data.inventory;
  const ai = data.ai;
  const bots = data.bots;
  const trend = data.trend.map((d) => ({ ...d, day: d.day.slice(5) }));
  const aiTasks = Object.entries(ai.by_task).map(([task, tokens]) => ({
    task: task.replace(/_/g, " "),
    tokens,
  }));
  const stockChart = inv.stock.map((s) => ({
    code: s.code,
    "On hand": s.on_hand,
    Minimum: s.min,
  }));
  const late = data.late.map((r) => ({
    ...r,
    scheduled: r.scheduled?.slice(0, 10),
  }));
  const tasks = data.tasks.map((t) => ({ ...t, due: t.due || "-" }));
  const challans = Object.entries(data.challans);

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Dashboard"
        subtitle="Purchase Orders  |  Goods Receipt & Reorder"
        onRefresh={load}
      />
      <PeriodBar value={period} onChange={setPeriod} />
      {error && <Alert severity="error">{error}</Alert>}

      {/* KPI strip */}
      <Box
        sx={{
          display: "grid",
          gap: 1.5,
          gridTemplateColumns: "repeat(auto-fill, minmax(175px, 1fr))",
        }}
      >
        <StatTile
          label="Open RFQs"
          value={num(p.rfqs_draft + p.rfqs_sent)}
          hint={`${p.rfqs_sent} sent · ${p.rfqs_draft} drafted`}
          onClick={() => nav("/purchase?tab=rfq")}
        />
        <StatTile
          label="POs Confirmed"
          value={num(p.pos_confirmed)}
          tone="good"
          hint={`${num(p.cancelled)} cancelled`}
          onClick={() => nav("/purchase?tab=po")}
        />
        <StatTile
          label="Confirmed Spend"
          value={inr(p.total_spend)}
          hint={`UC1 RFQs ${num(p.uc1_rfqs)} · Reorder ${num(p.reorder_rfqs)}`}
          onClick={() => nav("/reports")}
        />
        <StatTile
          label="Tasks Waiting"
          value={tasks.length}
          tone={tasks.length ? "warn" : "good"}
          hint={tasks.length ? "need a person" : "all clear"}
          onClick={() => nav("/activity")}
        />
        <StatTile
          label="Late Deliveries"
          value={inv.late_deliveries}
          tone={inv.late_deliveries ? "danger" : "good"}
          onClick={() => nav("/inventory?tab=late")}
        />
        <StatTile
          label="Open Receipts"
          value={inv.receipts_open}
          onClick={() => nav("/inventory?tab=receipts")}
        />
        <StatTile
          label="Goods Received"
          value={inv.receipts_done}
          tone="good"
          onClick={() => nav("/inventory?tab=receipts")}
        />
        <StatTile
          label="Backorders Open"
          value={inv.backorders_open}
          tone={inv.backorders_open ? "warn" : "good"}
          onClick={() => nav("/inventory?tab=receipts")}
        />
        <StatTile
          label="Below Minimum"
          value={inv.products_low}
          tone={inv.products_low ? "danger" : "good"}
          hint={inv.products_low ? "products to reorder" : "stock healthy"}
          onClick={() => nav("/inventory?tab=stock")}
        />
        <StatTile
          label="Stock Value"
          value={inr(inv.stock_value)}
          onClick={() => nav("/inventory?tab=stock")}
        />
        {SHOW_AI_AND_BOTS && (
          <>
            <StatTile
              label="AI Tokens"
              value={num(ai.total_tokens)}
              hint={`${num(ai.calls)} calls`}
            />
            <StatTile
              label="Bot Runs"
              value={`${bots.passed} / ${bots.failed}`}
              tone={bots.failed ? "danger" : "good"}
              hint="passed / failed"
            />
          </>
        )}
      </Box>

      {/* Challan status strip */}
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          gap: 1,
          flexWrap: "wrap",
          px: 2,
          py: 1,
          border: `1px solid ${SANMAR.border}`,
          borderRadius: 2,
          bgcolor: "background.paper",
        }}
      >
        <Typography variant="body2" sx={{ fontWeight: 700, mr: 1 }}>
          Delivery challans (UC2)
        </Typography>
        {challans.length === 0 ? (
          <Typography variant="body2" color="text.secondary">
            No challans in this period
          </Typography>
        ) : (
          challans.map(([status, count]) => (
            <Chip
              key={status}
              size="small"
              variant="outlined"
              color={CHALLAN_COLOUR(status)}
              label={`${status.replace(/_/g, " ")}: ${count}`}
              onClick={() => nav("/inventory?tab=challans")}
            />
          ))
        )}
      </Box>

      {/* Charts */}
      <Box
        sx={{
          display: "grid",
          gap: 2,
          gridTemplateColumns: { xs: "1fr", md: "1fr 1fr", xl: "1fr 1fr 1fr" },
        }}
      >
        <ChartCard title="RFQs & POs (30 days)">
          <LineChart
            data={trend}
            margin={{ top: 8, right: 12, left: -18, bottom: 0 }}
          >
            <CartesianGrid
              stroke={SANMAR.border}
              strokeDasharray="3 3"
              vertical={false}
            />
            <XAxis dataKey="day" {...axis} minTickGap={16} />
            <YAxis allowDecimals={false} {...axis} />
            <Tooltip {...tip} />
            <Legend {...legend} />
            <Line
              type="monotone"
              dataKey="rfqs_created"
              name="RFQs created"
              stroke={SANMAR.lime}
              strokeWidth={2}
              dot={false}
            />
            <Line
              type="monotone"
              dataKey="pos_confirmed"
              name="POs confirmed"
              stroke={SANMAR.green}
              strokeWidth={2}
              dot={false}
            />
          </LineChart>
        </ChartCard>
        <ChartCard title="Spend by Vendor">
          <BarChart
            data={p.spend_by_vendor}
            layout="vertical"
            margin={{ top: 4, right: 12, left: 0, bottom: 0 }}
          >
            <CartesianGrid
              stroke={SANMAR.border}
              strokeDasharray="3 3"
              horizontal={false}
            />
            <XAxis
              type="number"
              {...axis}
              tickFormatter={(v) => `${Math.round(v / 1000)}k`}
            />
            <YAxis type="category" dataKey="vendor" width={150} {...axis} />
            <Tooltip {...tip} formatter={(v) => inr(v)} />
            <Bar
              dataKey="spend"
              name="Spend"
              fill={SANMAR.green}
              radius={[0, 4, 4, 0]}
              barSize={18}
            />
          </BarChart>
        </ChartCard>
        <ChartCard title="Stock On Hand vs Minimum">
          <BarChart
            data={stockChart}
            margin={{ top: 8, right: 12, left: -12, bottom: 0 }}
          >
            <CartesianGrid
              stroke={SANMAR.border}
              strokeDasharray="3 3"
              vertical={false}
            />
            <XAxis dataKey="code" {...axis} />
            <YAxis {...axis} />
            <Tooltip {...tip} />
            <Legend {...legend} />
            <Bar dataKey="On hand" fill={SANMAR.lime} radius={[4, 4, 0, 0]} />
            <Bar dataKey="Minimum" fill={SANMAR.grey} radius={[4, 4, 0, 0]} />
          </BarChart>
        </ChartCard>
        {SHOW_AI_AND_BOTS && (
          <ChartCard title="AI Tokens by Task">
            <BarChart data={aiTasks}>
              <CartesianGrid
                stroke={SANMAR.border}
                strokeDasharray="3 3"
                vertical={false}
              />
              <XAxis dataKey="task" {...axis} />
              <YAxis {...axis} />
              <Tooltip {...tip} formatter={(v) => num(v)} />
              <Bar
                dataKey="tokens"
                name="Tokens"
                fill={SANMAR.lime}
                radius={[4, 4, 0, 0]}
              />
            </BarChart>
          </ChartCard>
        )}
      </Box>

      {/* Lists */}
      <Box
        sx={{
          display: "grid",
          gap: 2,
          gridTemplateColumns: { xs: "1fr", lg: "1fr 1fr" },
        }}
      >
        <TableCard
          title="Late Deliveries"
          rows={late}
          empty="No late deliveries"
          onRowClick={() => nav("/inventory?tab=late")}
          columns={[
            {
              field: "reference",
              headerName: "Receipt",
              flex: 1,
              minWidth: 120,
            },
            { field: "po", headerName: "PO", width: 85 },
            { field: "vendor", headerName: "Vendor", flex: 1.4, minWidth: 150 },
            { field: "scheduled", headerName: "Expected", width: 110 },
            {
              field: "days_late",
              headerName: "Days Late",
              width: 90,
              type: "number",
              renderCell: (r) => (
                <b style={{ color: "#FF5A5A" }}>{r.row.days_late}</b>
              ),
            },
          ]}
        />
        <TableCard
          title="Tasks Waiting for a Person"
          rows={tasks}
          empty="Nothing waiting - all clear"
          onRowClick={() => nav("/activity")}
          columns={[
            { field: "task", headerName: "Task", flex: 1.6, minWidth: 200 },
            { field: "document", headerName: "Document", width: 95 },
            { field: "due", headerName: "Due", width: 105 },
            {
              field: "assigned_to",
              headerName: "Assigned To",
              flex: 1,
              minWidth: 120,
            },
          ]}
        />
      </Box>
    </Stack>
  );
}
