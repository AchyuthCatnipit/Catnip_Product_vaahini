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
import DataGrid from "../components/AppGrid";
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
// One colour rule for every score column (Score, Delivery, Quality, Price, On Time)
const LEVELS = [
  { min: 80, color: "#5FD34A", label: "80+ Excellent" },
  { min: 60, color: "#FFC83D", label: "60-79 Good" },
  { min: 40, color: "#FF8A3D", label: "40-59 Fair" },
  { min: 0, color: "#F44336", label: "Below 40 Poor" },
];
const NO_DATA = "#8A8F98";
const scoreColor = (s) =>
  s == null ? NO_DATA : LEVELS.find((l) => s >= l.min).color;

function Bar({ value }) {
  if (value == null)
    return (
      <Typography variant="body2" sx={{ color: NO_DATA }}>
        No data
      </Typography>
    );
  const colour = scoreColor(value);
  return (
    <Box sx={{ width: "100%", display: "flex", alignItems: "center", gap: 1 }}>
      <LinearProgress
        variant="determinate"
        value={value}
        sx={{
          flexGrow: 1,
          height: 8,
          borderRadius: 4,
          bgcolor: "rgba(255,255,255,0.10)", // neutral track: an empty bar looks empty
          "& .MuiLinearProgress-bar": { bgcolor: colour, borderRadius: 4 },
        }}
      />
      <Typography
        variant="body2"
        sx={{ width: 28, textAlign: "right", fontWeight: 700, color: colour }}
      >
        {value}
      </Typography>
    </Box>
  );
}

function Legend() {
  return (
    <Stack direction="row" sx={{ flexWrap: "wrap", gap: 1.5, mb: 1 }}>
      {[...LEVELS, { color: NO_DATA, label: "No data yet" }].map((l) => (
        <Box
          key={l.label}
          sx={{ display: "flex", alignItems: "center", gap: 0.6 }}
        >
          <Box
            sx={{
              width: 12,
              height: 12,
              borderRadius: "3px",
              bgcolor: l.color,
            }}
          />
          <Typography variant="caption" color="text.secondary">
            {l.label}
          </Typography>
        </Box>
      ))}
    </Stack>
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
        <Legend />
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
                  p.row.on_time_pct == null ? (
                    <Typography variant="body2" sx={{ color: NO_DATA }}>
                      -
                    </Typography>
                  ) : (
                    <Typography
                      variant="body2"
                      sx={{
                        fontWeight: 700,
                        color: scoreColor(p.row.on_time_pct),
                      }}
                    >
                      {p.row.on_time_pct}%
                    </Typography>
                  ),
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
                    <span
                      style={{
                        fontWeight: 700,
                        color: p.row.issues
                          ? p.row.issues > 2
                            ? "#F44336"
                            : "#FFC83D"
                          : "#5FD34A",
                      }}
                    >
                      {p.row.issues}
                    </span>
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
                          p.row.avg_price_diff_pct <= 0
                            ? "#5FD34A"
                            : p.row.avg_price_diff_pct > 10
                              ? "#F44336"
                              : "#FFC83D",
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
