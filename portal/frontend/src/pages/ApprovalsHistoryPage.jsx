import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Alert,
  Box,
  Chip,
  Stack,
  ToggleButton,
  ToggleButtonGroup,
  Tooltip,
  Typography,
} from "@mui/material";
import DataGrid from "../components/AppGrid";
import api, { errorText } from "../api";
import PageHeader from "../components/PageHeader";
import { SectionCard, StatTile } from "../components/Section";
import { dt, inr, inrShort, num } from "../utils/format";

const TYPES = {
  all: "All",
  uc1: "PO approvals",
  uc2: "Goods receipts",
  task: "Tasks",
};
const DECISIONS = {
  all: "All",
  Pending: "Pending",
  Approved: "Approved",
  Rejected: "Rejected",
};
const decisionColor = (d) =>
  d.startsWith("Approved")
    ? "success"
    : d.startsWith("Rejected")
      ? "error"
      : "default";
const small = { fontSize: "0.85rem", lineHeight: 1.4 };

export default function ApprovalsHistoryPage() {
  const navigate = useNavigate();
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [type, setType] = useState("all");
  const [decision, setDecision] = useState("all");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setRows((await api.get("/approval-history")).data);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    load();
  }, [load]);

  const shown = useMemo(
    () =>
      rows.filter(
        (r) =>
          (type === "all" || r.flow === type) &&
          (decision === "all" || r.decision.startsWith(decision)),
      ),
    [rows, type, decision],
  );
  const pendingCount = rows.filter((r) => r.decision === "Pending").length;
  const decided = rows.filter(
    (r) => r.flow !== "task" && r.decision !== "Pending",
  );
  const rejected = decided.filter((r) =>
    r.decision.startsWith("Rejected"),
  ).length;
  const approvedAmount = rows
    .filter((r) => r.flow === "uc1" && r.decision === "Approved")
    .reduce((s, r) => s + (r.amount || 0), 0);

  return (
    <Stack spacing={1.5}>
      <PageHeader
        title="Approvals History"
        subtitle="What is waiting and with whom, plus every approval, rejection and completed task"
        onRefresh={load}
      />
      {error && <Alert severity="error">{error}</Alert>}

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
        <StatTile label="Decisions" value={num(decided.length)} />
        <StatTile
          label="Approved"
          value={num(decided.filter((r) => r.decision === "Approved").length)}
          tone="good"
        />
        <StatTile
          label="Rejected"
          value={num(rejected)}
          tone={rejected ? "danger" : undefined}
        />
        <StatTile
          label="Pending"
          value={num(pendingCount)}
          tone={pendingCount ? "warn" : "good"}
          hint={pendingCount ? "click to show" : "nothing waiting"}
          onClick={() => setDecision(pendingCount ? "Pending" : "all")}
        />
        <StatTile
          label="Tasks Done"
          value={num(rows.filter((r) => r.flow === "task").length)}
        />
        <StatTile
          label="PO Value Approved"
          value={inrShort(approvedAmount)}
          hint="incl. GST"
        />
      </Box>

      <SectionCard
        title="History"
        action={
          <Stack direction="row" spacing={1} sx={{ flexWrap: "wrap" }}>
            <ToggleButtonGroup
              exclusive
              size="small"
              color="primary"
              value={type}
              onChange={(_, v) => v && setType(v)}
            >
              {Object.entries(TYPES).map(([k, v]) => (
                <ToggleButton key={k} value={k} sx={{ py: 0.25 }}>
                  {v}
                </ToggleButton>
              ))}
            </ToggleButtonGroup>
            <ToggleButtonGroup
              exclusive
              size="small"
              color="primary"
              value={decision}
              onChange={(_, v) => v && setDecision(v)}
            >
              {Object.entries(DECISIONS).map(([k, v]) => (
                <ToggleButton key={k} value={k} sx={{ py: 0.25 }}>
                  {v}
                </ToggleButton>
              ))}
            </ToggleButtonGroup>
          </Stack>
        }
      >
        <Box sx={{ height: "calc(100vh - 360px)", minHeight: 420 }}>
          <DataGrid
            rows={shown}
            getRowClassName={(p) =>
              p.row.decision === "Pending" ? "row-pending" : ""
            }
            loading={loading}
            density="compact"
            disableRowSelectionOnClick
            getRowHeight={() => "auto"}
            columnHeaderHeight={40}
            initialState={{ pagination: { paginationModel: { pageSize: 25 } } }}
            pageSizeOptions={[25, 50, 100]}
            sx={{
              border: 0,
              "& .MuiDataGrid-cell": { py: 0.75, alignItems: "flex-start" },
              "& .row-pending": { bgcolor: "rgba(255,176,32,0.07)" },
            }}
            columns={[
              {
                field: "at",
                headerName: "When",
                width: 150,
                renderCell: (p) => (
                  <Typography sx={small}>{dt(p.row.at)}</Typography>
                ),
              },
              {
                field: "type",
                headerName: "Type",
                width: 125,
                renderCell: (p) => (
                  <Chip size="small" variant="outlined" label={p.row.type} />
                ),
              },
              {
                field: "decision",
                headerName: "Decision",
                width: 165,
                renderCell: (p) => (
                  <Chip
                    size="small"
                    variant="outlined"
                    color={decisionColor(p.row.decision)}
                    label={p.row.decision}
                  />
                ),
              },
              {
                field: "pending_with",
                headerName: "Pending",
                width: 190,
                renderCell: (p) =>
                  p.row.decision === "Pending" ? (
                    <Box>
                      <Typography
                        sx={{
                          ...small,
                          whiteSpace: "normal",
                          fontWeight: 700,
                          color: "warning.main",
                        }}
                      >
                        With {p.row.pending_with}
                      </Typography>
                      <Typography variant="caption" color="text.secondary">
                        {p.row.waiting}
                      </Typography>
                    </Box>
                  ) : (
                    <Typography sx={small} color="text.secondary">
                      -
                    </Typography>
                  ),
              },
              {
                field: "user",
                headerName: "Approved / Rejected By",
                width: 190,
                renderCell: (p) => (
                  <Typography
                    sx={{
                      ...small,
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                    }}
                    title={p.row.user}
                  >
                    {p.row.user || "-"}
                  </Typography>
                ),
              },
              {
                field: "items",
                headerName: "What was decided",
                flex: 1,
                minWidth: 300,
                sortable: false,
                valueGetter: (v) => (v || []).join(" | "),
                renderCell: (p) => (
                  <Box sx={{ width: "100%" }}>
                    {p.row.items.length === 0 ? (
                      <Typography sx={small} color="text.secondary">
                        -
                      </Typography>
                    ) : (
                      p.row.items.map((t, i) => (
                        <Typography
                          key={i}
                          sx={{ ...small, whiteSpace: "normal" }}
                        >
                          {t}
                        </Typography>
                      ))
                    )}
                    {(p.row.po_links.length > 0 || p.row.source === "erp") && (
                      <Box
                        sx={{
                          display: "flex",
                          flexWrap: "wrap",
                          alignItems: "center",
                          gap: 0.5,
                          mt: 0.5,
                        }}
                      >
                        {p.row.po_links.map((po) => (
                          <Chip
                            key={po.name}
                            size="small"
                            variant="outlined"
                            color="primary"
                            label={po.name}
                            clickable={!!po.id}
                            onClick={() =>
                              po.id && navigate(`/purchase/order/${po.id}`)
                            }
                            sx={{ height: 20, fontSize: "0.75rem" }}
                          />
                        ))}
                        {p.row.source === "erp" && (
                          <Tooltip title="Recorded before snapshots existed - details taken from the ERP at the time of the decision">
                            <Typography
                              variant="caption"
                              color="text.secondary"
                              sx={{ ml: 0.5 }}
                            >
                              from ERP
                            </Typography>
                          </Tooltip>
                        )}
                      </Box>
                    )}
                  </Box>
                ),
              },
              {
                field: "amount",
                headerName: "Amount",
                width: 115,
                type: "number",
                renderCell: (p) => (
                  <Typography sx={small}>
                    {p.row.amount != null ? inr(p.row.amount) : "-"}
                  </Typography>
                ),
              },
              {
                field: "comment",
                headerName: "Comment",
                width: 140,
                renderCell: (p) => (
                  <Typography sx={{ ...small, whiteSpace: "normal" }}>
                    {p.row.comment || "-"}
                  </Typography>
                ),
              },
            ]}
          />
        </Box>
      </SectionCard>
    </Stack>
  );
}
