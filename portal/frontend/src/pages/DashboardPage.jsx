import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Alert,
  Box,
  Button,
  Chip,
  CircularProgress,
  Stack,
  Typography,
} from "@mui/material";
import RefreshIcon from "@mui/icons-material/Refresh";
import { DataGrid } from "@mui/x-data-grid";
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
const SHOW_AI_AND_BOTS = false; // turn on when use cases are integrated

const inr = (v) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(v || 0);
const num = (v) => new Intl.NumberFormat("en-IN").format(v || 0);
const grid = (min) => ({
  display: "grid",
  gap: 3,
  gridTemplateColumns: `repeat(auto-fit, minmax(${min}px, 1fr))`,
});
const axis = { stroke: SANMAR.grey, fontSize: 12 };
const tip = {
  contentStyle: {
    background: "#232323",
    border: `1px solid ${SANMAR.border}`,
    borderRadius: 8,
  },
  labelStyle: { color: SANMAR.light },
  itemStyle: { color: SANMAR.light },
};

function ChartCard({ title, children }) {
  return (
    <SectionCard title={title}>
      <Box sx={{ height: 290 }}>
        <ResponsiveContainer width="100%" height="100%">
          {children}
        </ResponsiveContainer>
      </Box>
    </SectionCard>
  );
}

function TableCard({ title, rows, columns, empty, onRowClick }) {
  return (
    <SectionCard title={title}>
      {rows.length === 0 ? (
        <Typography color="text.secondary" sx={{ py: 3, textAlign: "center" }}>
          {empty}
        </Typography>
      ) : (
        <Box sx={{ height: 330 }}>
          <DataGrid
            rows={rows}
            columns={columns}
            density="compact"
            disableRowSelectionOnClick
            onRowClick={onRowClick}
            pageSizeOptions={[5, 10]}
            initialState={{ pagination: { paginationModel: { pageSize: 5 } } }}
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
  const [loading, setLoading] = useState(false);
  const [updated, setUpdated] = useState(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.get("/dashboard");
      setData(res.data);
      setError("");
      setUpdated(new Date());
    } catch (e) {
      setError(errorText(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
    const timer = setInterval(load, 60000);
    return () => clearInterval(timer);
  }, [load]);

  if (!data) {
    return error ? (
      <Alert severity="error">{error}</Alert>
    ) : (
      <Box sx={{ display: "flex", justifyContent: "center", mt: 10 }}>
        <CircularProgress />
      </Box>
    );
  }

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

  return (
    <Stack spacing={3}>
      <Box
        sx={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 2,
        }}
      >
        <Box>
          <Typography variant="h4">Dashboard</Typography>
          <Typography color="text.secondary">
             Purchase Orders &nbsp;|&nbsp;  Goods
            Receipt &amp; Reorder
          </Typography>
        </Box>
        <Box sx={{ display: "flex", alignItems: "center", gap: 2 }}>
          {updated && (
            <Typography color="text.secondary">
              Updated {updated.toLocaleTimeString()}
            </Typography>
          )}
          <Button
            variant="outlined"
            color="success"
            startIcon={<RefreshIcon />}
            onClick={load}
            disabled={loading}
          >
            Refresh
          </Button>
        </Box>
      </Box>
      {error && <Alert severity="error">{error}</Alert>}

      {/* Row 1 - main tiles */}
      <Box sx={grid(260)}>
        <SectionCard title="Purchase">
          <StatTile
            label="RFQs Drafted"
            value={p.rfqs_draft}
            onClick={() => nav("/purchase?tab=rfq")}
          />
          <StatTile
            label="RFQs Sent"
            value={p.rfqs_sent}
            onClick={() => nav("/purchase?tab=rfq")}
          />
          <StatTile
            label="POs Confirmed"
            value={p.pos_confirmed}
            tone="good"
            onClick={() => nav("/purchase?tab=po")}
          />
          <StatTile
            label="Cancelled"
            value={p.cancelled}
            onClick={() => nav("/purchase?tab=cancel")}
          />
        </SectionCard>
        <SectionCard title="Approvals & Follow-up">
          <StatTile
            label="Tasks Waiting For You"
            value={tasks.length}
            tone={tasks.length ? "warn" : "good"}
            onClick={() => nav("/activity")}
          />
          <StatTile
            label="Late Deliveries"
            value={inv.late_deliveries}
            tone={inv.late_deliveries ? "danger" : "good"}
            onClick={() => nav("/inventory?tab=late")}
          />
        </SectionCard>
        <SectionCard title="Receipts">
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
        </SectionCard>
        <SectionCard title="Stock">
          <StatTile
            label="Products Below Minimum"
            value={inv.products_low}
            tone={inv.products_low ? "danger" : "good"}
            onClick={() => nav("/inventory?tab=stock")}
          />
          <StatTile
            label="Stock Value"
            value={inr(inv.stock_value)}
            onClick={() => nav("/inventory?tab=stock")}
          />
        </SectionCard>
      </Box>

      {/* Row 2 - spend, challans, AI, bots */}
      <Box sx={grid(260)}>
        <SectionCard title="Spend">
          <StatTile label="Total Confirmed Spend" value={inr(p.total_spend)} />
          <StatTile label="Use Case 1 RFQs" value={p.uc1_rfqs} />
          <StatTile label="Reorder RFQs (UC2)" value={p.reorder_rfqs} />
        </SectionCard>
        <SectionCard title="Challans (UC2)">
          {Object.keys(data.challans).length === 0 ? (
            <Typography
              color="text.secondary"
              sx={{ py: 2, textAlign: "center" }}
            >
              No challans in this run
            </Typography>
          ) : (
            <Box sx={{ display: "flex", flexWrap: "wrap", gap: 1, py: 1 }}>
              {Object.entries(data.challans).map(([status, count]) => (
                <Chip
                  key={status}
                  label={`${status.replace(/_/g, " ")}: ${count}`}
                  variant="outlined"
                  color={
                    status === "received" || status === "matched"
                      ? "success"
                      : [
                            "exception",
                            "manual_review",
                            "extraction_failed",
                            "receipt_error",
                          ].includes(status)
                        ? "warning"
                        : "default"
                  }
                  onClick={() => nav("/inventory?tab=challans")}
                />
              ))}
            </Box>
          )}
        </SectionCard>
        {SHOW_AI_AND_BOTS && (
          <>
            <SectionCard title="AI Usage">
              <StatTile label="Tokens Used" value={num(ai.total_tokens)} />
              <StatTile label="AI Calls" value={num(ai.calls)} />
            </SectionCard>
            <SectionCard title="Bot Runs">
              <StatTile label="Passed" value={bots.passed} tone="good" />
              <StatTile
                label="Failed"
                value={bots.failed}
                tone={bots.failed ? "danger" : "good"}
              />
            </SectionCard>
          </>
        )}
      </Box>

      {/* Row 3 - charts */}
      <Box sx={grid(440)}>
        <ChartCard title="RFQs Created & POs Confirmed (30 days)">
          <LineChart data={trend}>
            <CartesianGrid stroke={SANMAR.border} strokeDasharray="3 3" />
            <XAxis dataKey="day" {...axis} />
            <YAxis allowDecimals={false} {...axis} />
            <Tooltip {...tip} />
            <Legend />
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
        <ChartCard title="Spend By Vendor">
          <BarChart
            data={p.spend_by_vendor}
            layout="vertical"
            margin={{ left: 20 }}
          >
            <CartesianGrid stroke={SANMAR.border} strokeDasharray="3 3" />
            <XAxis
              type="number"
              {...axis}
              tickFormatter={(v) => `${Math.round(v / 1000)}k`}
            />
            <YAxis type="category" dataKey="vendor" width={170} {...axis} />
            <Tooltip {...tip} formatter={(v) => inr(v)} />
            <Bar
              dataKey="spend"
              name="Spend"
              fill={SANMAR.green}
              radius={[0, 6, 6, 0]}
            />
          </BarChart>
        </ChartCard>
        <ChartCard title="Stock On Hand vs Minimum">
          <BarChart data={stockChart}>
            <CartesianGrid stroke={SANMAR.border} strokeDasharray="3 3" />
            <XAxis dataKey="code" {...axis} />
            <YAxis {...axis} />
            <Tooltip {...tip} />
            <Legend />
            <Bar dataKey="On hand" fill={SANMAR.lime} radius={[6, 6, 0, 0]} />
            <Bar dataKey="Minimum" fill={SANMAR.grey} radius={[6, 6, 0, 0]} />
          </BarChart>
        </ChartCard>
        {SHOW_AI_AND_BOTS && (
          <ChartCard title="AI Tokens By Task">
            <BarChart data={aiTasks}>
              <CartesianGrid stroke={SANMAR.border} strokeDasharray="3 3" />
              <XAxis dataKey="task" {...axis} />
              <YAxis {...axis} />
              <Tooltip {...tip} formatter={(v) => num(v)} />
              <Bar
                dataKey="tokens"
                name="Tokens"
                fill={SANMAR.lime}
                radius={[6, 6, 0, 0]}
              />
            </BarChart>
          </ChartCard>
        )}
      </Box>

      {/* Row 4 - tables */}
      <Box sx={grid(520)}>
        <TableCard
          title="Late Deliveries"
          rows={late}
          empty="No late deliveries"
          onRowClick={() => nav("/inventory?tab=late")}
          columns={[
            { field: "reference", headerName: "Receipt", flex: 1 },
            { field: "po", headerName: "PO", width: 90 },
            { field: "vendor", headerName: "Vendor", flex: 1.4 },
            { field: "scheduled", headerName: "Expected", width: 110 },
            {
              field: "days_late",
              headerName: "Days Late",
              width: 95,
              type: "number",
            },
          ]}
        />
        <TableCard
          title="Tasks Waiting For A Person"
          rows={tasks}
          empty="Nothing waiting - all clear"
          onRowClick={() => nav("/activity")}
          columns={[
            { field: "task", headerName: "Task", flex: 1.6 },
            { field: "document", headerName: "Document", width: 100 },
            { field: "due", headerName: "Due", width: 110 },
            { field: "assigned_to", headerName: "Assigned To", flex: 1 },
          ]}
        />
      </Box>
    </Stack>
  );
}
