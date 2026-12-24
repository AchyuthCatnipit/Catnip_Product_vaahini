import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  Alert,
  Box,
  Chip,
  CircularProgress,
  Stack,
  Typography,
} from "@mui/material";
import DataGrid from '../components/AppGrid';
import api, { errorText } from "../api";
import PageHeader from "../components/PageHeader";
import DetailActions from "../components/DetailActions";
import { SectionCard, StatTile } from "../components/Section";
import { d, dt, inr, inrShort, num } from "../utils/format";

const grid = { "& .MuiDataGrid-row": { cursor: "pointer" } };

export default function VendorPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setError("");
    try {
      const r = await api.get(`/vendors/${id}`);
      setData(r.data);
    } catch (e) {
      setError(errorText(e));
    }
  }, [id]);
  useEffect(() => {
    setData(null);
    load();
  }, [load]);

  const v = data?.vendor;
  const s = data?.stats;
  const onTimeTone =
    s?.on_time_pct == null
      ? undefined
      : s.on_time_pct >= 90
        ? "good"
        : s.on_time_pct >= 70
          ? "warn"
          : "danger";
  const issues = s ? s.short + s.excess + s.wrong + s.duplicate : 0;

  return (
    <Stack spacing={2}>
      <PageHeader
        title={v ? v.name : "Vendor"}
        subtitle={
          v
            ? [
                v.email,
                v.phone,
                [v.city, v.state].filter(Boolean).join(", "),
                v.gstin && `GSTIN ${v.gstin}`,
              ]
                .filter(Boolean)
                .join(" · ")
            : "Loading..."
        }
        onRefresh={load}
        actions={<DetailActions backTo="/purchase?tab=vendors" />}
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
                md: "repeat(4, 1fr)",
              },
            }}
          >
            <StatTile label="Total Spend" value={inrShort(s.spend)} />
            <StatTile label="POs Confirmed" value={s.confirmed} />
            <StatTile
              label="Open Orders"
              value={s.open_orders}
              tone={s.open_orders ? "warn" : "good"}
            />
            <StatTile
              label="On-time Delivery"
              value={s.on_time_pct == null ? "-" : `${s.on_time_pct}%`}
              tone={onTimeTone}
            />
            <StatTile
              label="Late Right Now"
              value={s.late_open}
              tone={s.late_open ? "danger" : "good"}
            />
            <StatTile
              label="Challan Issues"
              value={issues}
              tone={issues ? "warn" : "good"}
            />
            <StatTile label="Reminders Sent" value={s.reminders} />
            <StatTile
              label="Avg Days Late"
              value={s.avg_late_days || 0}
              tone={s.avg_late_days > 3 ? "danger" : undefined}
            />
          </Box>

          <Stack direction="row" spacing={1} sx={{ flexWrap: "wrap", gap: 1 }}>
            <Typography color="text.secondary" sx={{ mr: 1 }}>
              Delivery quality:
            </Typography>
            <Chip
              size="small"
              color={s.short ? "warning" : "default"}
              variant="outlined"
              label={`Short ${s.short}`}
            />
            <Chip
              size="small"
              color={s.excess ? "warning" : "default"}
              variant="outlined"
              label={`Excess ${s.excess}`}
            />
            <Chip
              size="small"
              color={s.wrong ? "error" : "default"}
              variant="outlined"
              label={`Wrong product ${s.wrong}`}
            />
            <Chip
              size="small"
              color={s.duplicate ? "error" : "default"}
              variant="outlined"
              label={`Duplicate ${s.duplicate}`}
            />
            <Typography variant="body2" color="text.secondary">
              · {s.on_time} of {s.deliveries_done} deliveries on time ·{" "}
              {s.challans} challan(s) checked by AI
            </Typography>
          </Stack>

          <SectionCard title="Prices vs Other Vendors">
            <Box sx={{ height: Math.min(160 + data.prices.length * 44, 420) }}>
              <DataGrid
                rows={data.prices}
                density="compact"
                hideFooter
                disableRowSelectionOnClick
                columns={[
                  {
                    field: "product",
                    headerName: "Product",
                    flex: 1.5,
                    minWidth: 220,
                  },
                  {
                    field: "price",
                    headerName: "Their Price",
                    width: 120,
                    renderCell: (p) => inr(p.row.price),
                  },
                  {
                    field: "lead_days",
                    headerName: "Lead (days)",
                    width: 110,
                    type: "number",
                  },
                  {
                    field: "last_paid",
                    headerName: "Last Paid",
                    width: 150,
                    renderCell: (p) =>
                      p.row.last_paid != null
                        ? `${inr(p.row.last_paid)} (${p.row.last_po})`
                        : "-",
                  },
                  {
                    field: "best_other",
                    headerName: "Best Other Vendor",
                    flex: 1,
                    minWidth: 220,
                    renderCell: (p) =>
                      p.row.best_other != null
                        ? `${inr(p.row.best_other)} · ${p.row.best_vendor}`
                        : "Only supplier",
                  },
                  {
                    field: "diff_pct",
                    headerName: "Compared",
                    width: 150,
                    renderCell: (p) => {
                      const x = p.row.diff_pct;
                      if (x == null)
                        return (
                          <Chip
                            size="small"
                            variant="outlined"
                            label="No comparison"
                          />
                        );
                      if (x <= 0)
                        return (
                          <Chip
                            size="small"
                            color="success"
                            label={x === 0 ? "Same as best" : "Cheapest"}
                          />
                        );
                      return (
                        <Chip
                          size="small"
                          color={x > 10 ? "error" : "warning"}
                          label={`+${x}% vs best`}
                        />
                      );
                    },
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
            <SectionCard title="Recent Orders">
              <Box sx={{ height: 420 }}>
                <DataGrid
                  rows={data.orders}
                  density="compact"
                  disableRowSelectionOnClick
                  sx={grid}
                  onRowClick={(p) => navigate(`/purchase/order/${p.row.id}`)}
                  columns={[
                    { field: "name", headerName: "PO", width: 100 },
                    { field: "state", headerName: "Status", width: 140 },
                    {
                      field: "date",
                      headerName: "Date",
                      width: 120,
                      renderCell: (p) => d(p.row.date),
                    },
                    {
                      field: "origin",
                      headerName: "Source",
                      flex: 1,
                      minWidth: 120,
                    },
                    {
                      field: "total",
                      headerName: "Total",
                      width: 130,
                      renderCell: (p) => inr(p.row.total),
                    },
                  ]}
                />
              </Box>
            </SectionCard>
            <SectionCard title="Deliveries">
              <Box sx={{ height: 420 }}>
                <DataGrid
                  rows={data.deliveries}
                  density="compact"
                  disableRowSelectionOnClick
                  sx={grid}
                  onRowClick={(p) => navigate(`/inventory/receipt/${p.row.id}`)}
                  columns={[
                    { field: "name", headerName: "Receipt", width: 150 },
                    { field: "origin", headerName: "PO", width: 90 },
                    {
                      field: "scheduled",
                      headerName: "Due",
                      width: 110,
                      renderCell: (p) => d(p.row.scheduled),
                    },
                    {
                      field: "done",
                      headerName: "Received",
                      width: 160,
                      renderCell: (p) => (p.row.done ? dt(p.row.done) : "-"),
                    },
                    {
                      field: "late_days",
                      headerName: "Timing",
                      width: 130,
                      renderCell: (p) => {
                        const late = p.row.late_days;
                        if (p.row.status === "Cancelled") return "-";
                        if (!late)
                          return (
                            <Chip
                              size="small"
                              color="success"
                              variant="outlined"
                              label="On time"
                            />
                          );
                        return (
                          <Chip
                            size="small"
                            color={late >= 7 ? "error" : "warning"}
                            label={`${num(late)} day(s) late${p.row.status === "Done" ? "" : " - open"}`}
                          />
                        );
                      },
                    },
                  ]}
                />
              </Box>
            </SectionCard>
          </Box>
        </>
      )}
    </Stack>
  );
}
