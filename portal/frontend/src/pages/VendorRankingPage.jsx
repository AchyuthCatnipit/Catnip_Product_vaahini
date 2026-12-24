import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Alert,
  Box,
  Chip,
  LinearProgress,
  Stack,
  Tooltip,
  Typography,
} from "@mui/material";
import DataGrid from '../components/AppGrid';
import api, { errorText } from "../api";
import PageHeader from "../components/PageHeader";
import DetailActions from "../components/DetailActions";
import { SectionCard, StatTile } from "../components/Section";
import { inrShort, num } from "../utils/format";

const BADGE = {
  "Best overall": { icon: "🏆", color: "success" },
  "Best price": { icon: "💰", color: "success" },
  "Most reliable": { icon: "🚚", color: "success" },
  "Needs attention": { icon: "⚠️", color: "error" },
};
const scoreColor = (s) =>
  s == null ? "inherit" : s >= 80 ? "#5FD34A" : s >= 60 ? "#FFB300" : "#F44336";

function Bar({ value }) {
  if (value == null)
    return (
      <Typography variant="body2" color="text.secondary">
        -
      </Typography>
    );
  return (
    <Box sx={{ width: "100%", display: "flex", alignItems: "center", gap: 1 }}>
      <LinearProgress
        variant="determinate"
        value={value}
        sx={{
          flexGrow: 1,
          height: 8,
          borderRadius: 4,
          "& .MuiLinearProgress-bar": { bgcolor: scoreColor(value) },
        }}
      />
      <Typography variant="body2" sx={{ width: 28, textAlign: "right" }}>
        {value}
      </Typography>
    </Box>
  );
}

export default function VendorRankingPage() {
  const navigate = useNavigate();
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setRows((await api.get("/vendors")).data);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    load();
  }, [load]);

  const best = rows.find((r) => r.badges.includes("Best overall"));
  const attention = rows.filter((r) =>
    r.badges.includes("Needs attention"),
  ).length;

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Vendor Ranking"
        subtitle="Who delivers on time, with the fewest problems, at the best price"
        onRefresh={load}
        actions={<DetailActions backTo="/purchase?tab=vendors" />}
      />
      {error && <Alert severity="error">{error}</Alert>}

      <Box
        sx={{
          display: "grid",
          gap: 2,
          gridTemplateColumns: { xs: "repeat(2, 1fr)", md: "repeat(4, 1fr)" },
        }}
      >
        <StatTile label="Vendors" value={num(rows.length)} />
        <StatTile
          label="Best Overall"
          value={best ? best.vendor : "-"}
          tone="good"
        />
        <StatTile
          label="Best Score"
          value={best ? `${best.score} / 100` : "-"}
          tone="good"
        />
        <StatTile
          label="Needs Attention"
          value={num(attention)}
          tone={attention ? "danger" : undefined}
        />
      </Box>

      <SectionCard title="Ranking">
        <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
          Score = Delivery 40% + Quality 30% + Price 30%. Parts with no data yet
          are left out. Hover a score for the breakdown, click a row to open the
          vendor.
        </Typography>
        <Box sx={{ height: Math.min(170 + rows.length * 52, 640) }}>
          <DataGrid
            rows={rows}
            loading={loading}
            density="compact"
            hideFooter
            disableRowSelectionOnClick
            getRowHeight={() => "auto"}
            sx={{
              "& .MuiDataGrid-row": { cursor: "pointer" },
              "& .MuiDataGrid-cell": {
                py: 1,
                display: "flex",
                alignItems: "center",
              },
            }}
            onRowClick={(p) => navigate(`/purchase/vendor/${p.row.id}`)}
            columns={[
              {
                field: "rank",
                headerName: "#",
                width: 55,
                type: "number",
                renderCell: (p) => p.row.rank ?? "-",
              },
              {
                field: "vendor",
                headerName: "Vendor",
                flex: 1,
                minWidth: 220,
                renderCell: (p) => (
                  <Stack spacing={0.5}>
                    <Typography sx={{ fontWeight: 700 }}>
                      {p.row.vendor}
                    </Typography>
                    {p.row.badges.length > 0 && (
                      <Stack
                        direction="row"
                        sx={{ flexWrap: "wrap", gap: 0.5 }}
                      >
                        {p.row.badges.map((b) => (
                          <Chip
                            key={b}
                            size="small"
                            variant="outlined"
                            color={BADGE[b]?.color}
                            label={`${BADGE[b]?.icon || ""} ${b}`}
                          />
                        ))}
                      </Stack>
                    )}
                  </Stack>
                ),
              },
              {
                field: "score",
                headerName: "Score",
                width: 95,
                type: "number",
                renderCell: (p) =>
                  p.row.score == null ? (
                    <Typography variant="body2" color="text.secondary">
                      Not enough data
                    </Typography>
                  ) : (
                    <Tooltip
                      title={`Delivery ${p.row.delivery ?? "-"} · Quality ${p.row.quality ?? "-"} · Price ${p.row.price ?? "-"}`}
                    >
                      <Typography
                        variant="h6"
                        sx={{ fontWeight: 800, color: scoreColor(p.row.score) }}
                      >
                        {p.row.score}
                      </Typography>
                    </Tooltip>
                  ),
              },
              {
                field: "delivery",
                headerName: "Delivery",
                width: 130,
                renderCell: (p) => <Bar value={p.row.delivery} />,
              },
              {
                field: "quality",
                headerName: "Quality",
                width: 130,
                renderCell: (p) => <Bar value={p.row.quality} />,
              },
              {
                field: "price",
                headerName: "Price",
                width: 130,
                renderCell: (p) => <Bar value={p.row.price} />,
              },
              {
                field: "on_time_pct",
                headerName: "On Time",
                width: 90,
                type: "number",
                renderCell: (p) =>
                  p.row.on_time_pct == null ? "-" : `${p.row.on_time_pct}%`,
              },
              {
                field: "issues",
                headerName: "Issues",
                width: 90,
                type: "number",
                renderCell: (p) => (
                  <Tooltip
                    title={`Short ${p.row.short} · Excess ${p.row.excess} · Wrong ${p.row.wrong} · Duplicate ${p.row.duplicate} · in ${p.row.receipts} receipt(s)`}
                  >
                    <span>{p.row.issues}</span>
                  </Tooltip>
                ),
              },
              {
                field: "avg_price_diff_pct",
                headerName: "Price vs Others",
                width: 130,
                type: "number",
                renderCell: (p) =>
                  p.row.avg_price_diff_pct == null ? (
                    "-"
                  ) : (
                    <span
                      style={{
                        color:
                          p.row.avg_price_diff_pct <= 0 ? "#5FD34A" : "#FFB300",
                      }}
                    >
                      {p.row.avg_price_diff_pct > 0 ? "+" : ""}
                      {p.row.avg_price_diff_pct}%
                    </span>
                  ),
              },
              {
                field: "late_open",
                headerName: "Late Now",
                width: 90,
                type: "number",
              },
              {
                field: "spend",
                headerName: "Spend",
                width: 100,
                type: "number",
                renderCell: (p) => inrShort(p.row.spend),
              },
              { field: "pos", headerName: "POs", width: 70, type: "number" },
            ]}
          />
        </Box>
      </SectionCard>
    </Stack>
  );
}
