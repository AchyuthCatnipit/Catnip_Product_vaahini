import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  Alert,
  Box,
  Chip,
  CircularProgress,
  Stack,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from "@mui/material";
import DataGrid from '../components/AppGrid';
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import api, { errorText } from "../api";
import { SANMAR } from "../theme";
import PageHeader from "../components/PageHeader";
import DetailActions from "../components/DetailActions";
import { SectionCard, StatTile } from "../components/Section";
import { d, dt, inr, inrShort, num } from "../utils/format";

const grid = { "& .MuiDataGrid-row": { cursor: "pointer" } };
const shortDay = (s) =>
  new Date(s).toLocaleDateString("en-IN", { day: "2-digit", month: "short" });

export default function ProductPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [days, setDays] = useState(90);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setError("");
    try {
      const r = await api.get(`/products/${id}`, { params: { days } });
      setData(r.data);
    } catch (e) {
      setError(errorText(e));
    }
  }, [id, days]);
  useEffect(() => {
    load();
  }, [load]);

  const p = data?.product;
  const s = data?.stock;

  return (
    <Stack spacing={2}>
      <PageHeader
        title={p ? `${p.code ? `[${p.code}] ` : ""}${p.name}` : "Product"}
        subtitle={
          p ? `Unit: ${p.uom} · Cost ${inr(p.cost)} per unit` : "Loading..."
        }
        onRefresh={load}
        actions={<DetailActions backTo="/inventory?tab=stock" />}
      />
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
            <StatTile
              label="On Hand"
              value={num(s.on_hand)}
              tone={s.status === "LOW" ? "danger" : "good"}
            />
            <StatTile label="Incoming" value={num(s.incoming)} />
            <StatTile label="Forecast" value={num(s.forecast)} />
            <StatTile
              label="Min / Max"
              value={`${num(s.min)} / ${num(s.max)}`}
            />
            <StatTile label="Stock Value" value={inrShort(s.value)} />
            <StatTile
              label="Status"
              value={s.status}
              tone={s.status === "LOW" ? "danger" : "good"}
            />
          </Box>

          <SectionCard title="Stock History">
            <Box
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 2,
                flexWrap: "wrap",
                mb: 1,
              }}
            >
              <ToggleButtonGroup
                exclusive
                size="small"
                color="primary"
                value={days}
                onChange={(_, v) => v && setDays(v)}
              >
                <ToggleButton value={30}>30 days</ToggleButton>
                <ToggleButton value={90}>90 days</ToggleButton>
                <ToggleButton value={180}>180 days</ToggleButton>
              </ToggleButtonGroup>
              <Typography variant="body2" color="text.secondary">
                Dashed lines: <span style={{ color: "#F44336" }}>minimum</span>{" "}
                and <span style={{ color: SANMAR.green }}>maximum</span> stock
                level
              </Typography>
            </Box>
            <Box sx={{ height: 320 }}>
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={data.history}
                  margin={{ top: 10, right: 20, left: 0, bottom: 0 }}
                >
                  <CartesianGrid stroke="rgba(255,255,255,0.06)" />
                  <XAxis
                    dataKey="day"
                    tickFormatter={shortDay}
                    stroke={SANMAR.grey}
                    minTickGap={24}
                  />
                  <YAxis stroke={SANMAR.grey} />
                  <Tooltip
                    contentStyle={{
                      background: SANMAR.dark,
                      border: `1px solid ${SANMAR.border}`,
                    }}
                    labelFormatter={(v) => d(v)}
                    formatter={(v) => [num(v), "Stock"]}
                  />
                  {s.min > 0 && (
                    <ReferenceLine
                      y={s.min}
                      stroke="#F44336"
                      strokeDasharray="6 4"
                      label={{
                        value: "Min",
                        fill: "#F44336",
                        position: "insideTopLeft",
                      }}
                    />
                  )}
                  {s.max > 0 && (
                    <ReferenceLine
                      y={s.max}
                      stroke={SANMAR.green}
                      strokeDasharray="6 4"
                      label={{
                        value: "Max",
                        fill: SANMAR.green,
                        position: "insideTopLeft",
                      }}
                    />
                  )}
                  <Line
                    type="stepAfter"
                    dataKey="stock"
                    stroke={SANMAR.lime}
                    strokeWidth={2.5}
                    dot={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </Box>
          </SectionCard>

          <Box
            sx={{
              display: "grid",
              gap: 2,
              gridTemplateColumns: { xs: "1fr", lg: "1fr 1fr" },
            }}
          >
            <SectionCard title="Vendors Who Supply It">
              <Box
                sx={{ height: Math.min(170 + data.vendors.length * 44, 420) }}
              >
                <DataGrid
                  rows={data.vendors}
                  density="compact"
                  hideFooter
                  disableRowSelectionOnClick
                  sx={grid}
                  onRowClick={(r) =>
                    navigate(`/purchase/vendor/${r.row.vendor_id}`)
                  }
                  columns={[
                    {
                      field: "vendor",
                      headerName: "Vendor",
                      flex: 1.2,
                      minWidth: 180,
                    },
                    {
                      field: "price",
                      headerName: "Price",
                      width: 100,
                      renderCell: (r) => inr(r.row.price),
                    },
                    {
                      field: "lead_days",
                      headerName: "Lead",
                      width: 80,
                      type: "number",
                    },
                    {
                      field: "min_qty",
                      headerName: "Min Qty",
                      width: 90,
                      type: "number",
                    },
                    {
                      field: "last_paid",
                      headerName: "Last Paid",
                      width: 150,
                      renderCell: (r) =>
                        r.row.last_paid != null
                          ? `${inr(r.row.last_paid)} (${r.row.last_po})`
                          : "-",
                    },
                    {
                      field: "tags",
                      headerName: "",
                      width: 170,
                      sortable: false,
                      disableExport: true,
                      renderCell: (r) => (
                        <Stack
                          direction="row"
                          spacing={0.5}
                          sx={{ alignItems: "center", height: "100%" }}
                        >
                          {r.row.tags.map((t) => (
                            <Chip
                              key={t}
                              size="small"
                              color="success"
                              variant="outlined"
                              label={t}
                            />
                          ))}
                        </Stack>
                      ),
                    },
                  ]}
                />
              </Box>
            </SectionCard>

            <SectionCard title="Open Orders">
              <Box
                sx={{
                  height: Math.min(170 + data.open_orders.length * 44, 420),
                }}
              >
                <DataGrid
                  rows={data.open_orders}
                  density="compact"
                  hideFooter
                  disableRowSelectionOnClick
                  sx={grid}
                  onRowClick={(r) => navigate(`/purchase/order/${r.row.po_id}`)}
                  columns={[
                    { field: "po", headerName: "PO", width: 90 },
                    {
                      field: "vendor",
                      headerName: "Vendor",
                      flex: 1,
                      minWidth: 160,
                    },
                    { field: "state", headerName: "Status", width: 130 },
                    {
                      field: "qty",
                      headerName: "Ordered",
                      width: 90,
                      type: "number",
                    },
                    {
                      field: "received",
                      headerName: "Received",
                      width: 90,
                      type: "number",
                    },
                    {
                      field: "expected",
                      headerName: "Expected",
                      width: 110,
                      renderCell: (r) => d(r.row.expected),
                    },
                  ]}
                />
              </Box>
            </SectionCard>
          </Box>

          <SectionCard title="Recent Stock Movements">
            <Box sx={{ height: 420 }}>
              <DataGrid
                rows={data.moves}
                density="compact"
                disableRowSelectionOnClick
                columns={[
                  {
                    field: "date",
                    headerName: "Date",
                    width: 180,
                    renderCell: (r) => dt(r.row.date),
                  },
                  {
                    field: "type",
                    headerName: "Movement",
                    width: 120,
                    renderCell: (r) => (
                      <Chip
                        size="small"
                        color={r.row.type === "In" ? "success" : "warning"}
                        variant="outlined"
                        label={r.row.type === "In" ? "▲ In" : "▼ Out"}
                      />
                    ),
                  },
                  {
                    field: "qty",
                    headerName: "Quantity",
                    width: 110,
                    type: "number",
                    renderCell: (r) => num(r.row.qty),
                  },
                  {
                    field: "reference",
                    headerName: "Reference",
                    flex: 1,
                    minWidth: 200,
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
