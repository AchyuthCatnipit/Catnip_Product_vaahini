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
import { DataGrid } from "@mui/x-data-grid";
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
const DECISIONS = { all: "All", Approved: "Approved", Rejected: "Rejected" };
const decisionColor = (d) =>
  d.startsWith("Approved")
    ? "success"
    : d.startsWith("Rejected")
      ? "error"
      : "default";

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
  const decided = rows.filter((r) => r.flow !== "task");
  const approvedAmount = rows
    .filter((r) => r.flow === "uc1" && r.decision === "Approved")
    .reduce((s, r) => s + (r.amount || 0), 0);

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Approvals History"
        subtitle="Every approval, rejection and completed task - who, when and what"
        onRefresh={load}
      />
      {error && <Alert severity="error">{error}</Alert>}

      <Box
        sx={{
          display: "grid",
          gap: 2,
          gridTemplateColumns: { xs: "repeat(2, 1fr)", md: "repeat(4, 1fr)" },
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
          value={num(
            decided.filter((r) => r.decision.startsWith("Rejected")).length,
          )}
          tone={
            decided.some((r) => r.decision.startsWith("Rejected"))
              ? "danger"
              : undefined
          }
        />
        <StatTile label="PO Value Approved" value={inrShort(approvedAmount)} />
      </Box>

      <Box sx={{ display: "flex", gap: 2, flexWrap: "wrap" }}>
        <ToggleButtonGroup
          exclusive
          size="small"
          color="primary"
          value={type}
          onChange={(_, v) => v && setType(v)}
        >
          {Object.entries(TYPES).map(([k, v]) => (
            <ToggleButton key={k} value={k}>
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
            <ToggleButton key={k} value={k}>
              {v}
            </ToggleButton>
          ))}
        </ToggleButtonGroup>
      </Box>

      <SectionCard title="History">
        <Box sx={{ height: 640 }}>
          <DataGrid
            rows={shown}
            loading={loading}
            density="compact"
            disableRowSelectionOnClick
            getRowHeight={() => "auto"}
            initialState={{ pagination: { paginationModel: { pageSize: 25 } } }}
            pageSizeOptions={[25, 50, 100]}
            sx={{ "& .MuiDataGrid-cell": { py: 1 } }}
            columns={[
              {
                field: "at",
                headerName: "When",
                width: 165,
                renderCell: (p) => dt(p.row.at),
              },
              {
                field: "type",
                headerName: "Type",
                width: 140,
                renderCell: (p) => (
                  <Chip size="small" variant="outlined" label={p.row.type} />
                ),
              },
              {
                field: "decision",
                headerName: "Decision",
                width: 120,
                renderCell: (p) => (
                  <Chip
                    size="small"
                    color={decisionColor(p.row.decision)}
                    variant="outlined"
                    label={p.row.decision}
                  />
                ),
              },
              { field: "user", headerName: "By", width: 200 },
              {
                field: "items",
                headerName: "What was decided",
                flex: 1,
                minWidth: 340,
                sortable: false,
                valueGetter: (v) => (v || []).join(" | "),
                renderCell: (p) => (
                  <Stack spacing={0.5} sx={{ py: 0.5 }}>
                    {p.row.items.length === 0 && (
                      <Typography variant="body2" color="text.secondary">
                        -
                      </Typography>
                    )}
                    {p.row.items.map((t, i) => (
                      <Typography
                        key={i}
                        variant="body2"
                        sx={{ whiteSpace: "normal" }}
                      >
                        {t}
                      </Typography>
                    ))}
                    {p.row.po_links.length > 0 && (
                      <Stack
                        direction="row"
                        sx={{ flexWrap: "wrap", gap: 0.5 }}
                      >
                        {p.row.po_links.map((po) => (
                          <Chip
                            key={po.name}
                            size="small"
                            clickable={!!po.id}
                            label={po.name}
                            color="primary"
                            variant="outlined"
                            onClick={() =>
                              po.id && navigate(`/purchase/order/${po.id}`)
                            }
                          />
                        ))}
                        {p.row.source === "erp" && (
                          <Tooltip title="Recorded before snapshots existed - details taken from the ERP at the time of the decision">
                            <Chip size="small" label="from ERP" />
                          </Tooltip>
                        )}
                      </Stack>
                    )}
                  </Stack>
                ),
              },
              {
                field: "amount",
                headerName: "Amount",
                width: 130,
                type: "number",
                renderCell: (p) =>
                  p.row.amount != null ? inr(p.row.amount) : "-",
              },
              {
                field: "comment",
                headerName: "Comment",
                width: 220,
                renderCell: (p) => (
                  <Typography variant="body2" sx={{ whiteSpace: "normal" }}>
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
