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
import DetailActions from "../components/DetailActions";
import { SectionCard, StatTile } from "../components/Section";
import { dt, num } from "../utils/format";

const VIEWS = {
  all: "All",
  issues: "Needs checking",
  progress: "In progress",
  matched: "Matched",
};
const small = { fontSize: "0.85rem", lineHeight: 1.4 };
const q = (v) => (v == null ? "-" : num(v));

function Status({ label, tone }) {
  if (!label || label === "-")
    return (
      <Typography sx={small} color="text.secondary">
        -
      </Typography>
    );
  return (
    <Chip
      size="small"
      variant={tone === "success" ? "filled" : "outlined"}
      color={tone === "default" ? "default" : tone}
      label={label}
      sx={{ maxWidth: "100%" }}
    />
  );
}

export default function PoMatchPage() {
  const navigate = useNavigate();
  const [rows, setRows] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [view, setView] = useState("all");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setRows((await api.get("/purchase/match")).data);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    load();
  }, [load]);

  const count = (fn) => rows.filter(fn).length;
  const matched = count((r) => r.overall_tone === "success");
  const issues = count((r) => ["error", "warning"].includes(r.overall_tone));
  const waitingDelivery = count(
    (r) => r.receipt_check === "Waiting for delivery",
  );
  const short = count((r) => r.receipt_check.startsWith("Short"));
  const notOrdered = count(
    (r) => r.pr_tone === "info" || r.pr_check === "Not ordered",
  );

  const shown = useMemo(
    () =>
      rows.filter((r) =>
        view === "all"
          ? true
          : view === "matched"
            ? r.overall_tone === "success"
            : view === "issues"
              ? ["error", "warning"].includes(r.overall_tone)
              : r.overall_tone === "info",
      ),
    [rows, view],
  );

  return (
    <Stack spacing={1.5}>
      <PageHeader
        title="PR → PO → Receipt Match"
        subtitle="Step 1: requested vs ordered · Step 2: ordered vs received · Invoice step comes with the invoice use case"
        onRefresh={load}
        actions={<DetailActions backTo="/purchase" />}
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
        <StatTile
          label="Request Lines"
          value={num(rows.length)}
          onClick={() => setView("all")}
        />
        <StatTile
          label="Fully Matched"
          value={num(matched)}
          tone="good"
          hint="PR = PO = received"
          onClick={() => setView("matched")}
        />
        <StatTile
          label="Needs Checking"
          value={num(issues)}
          tone={issues ? "danger" : "good"}
          hint="short, excess or qty differs"
          onClick={() => setView("issues")}
        />
        <StatTile
          label="Short Delivery"
          value={num(short)}
          tone={short ? "warn" : undefined}
          hint="rest on backorder"
        />
        <StatTile
          label="Waiting Delivery"
          value={num(waitingDelivery)}
          hint="PO confirmed"
          onClick={() => setView("progress")}
        />
        <StatTile
          label="Not Yet Ordered"
          value={num(notOrdered)}
          hint="quotes / approval / rejected"
          onClick={() => setView("progress")}
        />
      </Box>

      <SectionCard
        title="Match by Request Line"
        action={
          <ToggleButtonGroup
            exclusive
            size="small"
            color="primary"
            value={view}
            onChange={(_, v) => v && setView(v)}
          >
            {Object.entries(VIEWS).map(([k, v]) => (
              <ToggleButton key={k} value={k} sx={{ py: 0.25 }}>
                {v}
              </ToggleButton>
            ))}
          </ToggleButtonGroup>
        }
      >
        <Box sx={{ height: "calc(100vh - 380px)", minHeight: 420 }}>
          <DataGrid
            rows={shown}
            loading={loading}
            density="compact"
            disableRowSelectionOnClick
            getRowHeight={() => "auto"}
            columnHeaderHeight={40}
            initialState={{ pagination: { paginationModel: { pageSize: 25 } } }}
            pageSizeOptions={[25, 50, 100]}
            sx={{
              border: 0,
              "& .MuiDataGrid-cell": {
                py: 0.75,
                display: "flex",
                alignItems: "center",
              },
            }}
            columns={[
              {
                field: "batch",
                headerName: "Request",
                width: 175,
                renderCell: (p) => (
                  <Box>
                    <Typography sx={{ ...small, fontWeight: 600 }}>
                      {p.row.batch}
                    </Typography>
                    <Typography variant="caption" color="text.secondary">
                      {dt(p.row.at)} · {p.row.requested_by}
                    </Typography>
                  </Box>
                ),
              },
              {
                field: "product",
                headerName: "Product",
                flex: 1,
                minWidth: 200,
                renderCell: (p) => (
                  <Typography sx={{ ...small, whiteSpace: "normal" }}>
                    {p.row.product}
                  </Typography>
                ),
              },
              {
                field: "pos",
                headerName: "PO",
                width: 165,
                sortable: false,
                valueGetter: (v) => (v || []).map((x) => x.name).join(", "),
                renderCell: (p) =>
                  p.row.pos.length ? (
                    <Stack spacing={0.25}>
                      {p.row.pos.map((po) => (
                        <Tooltip key={po.id} title={po.vendor}>
                          <Chip
                            size="small"
                            variant="outlined"
                            color="primary"
                            label={po.name}
                            clickable
                            onClick={() => navigate(`/purchase/order/${po.id}`)}
                            sx={{ height: 20, fontSize: "0.75rem" }}
                          />
                        </Tooltip>
                      ))}
                    </Stack>
                  ) : (
                    <Typography sx={small} color="text.secondary">
                      {p.row.rfqs ? `${p.row.rfqs} RFQ(s)` : "-"}
                    </Typography>
                  ),
              },
              {
                field: "requested",
                headerName: "Requested",
                width: 95,
                type: "number",
                renderCell: (p) => q(p.row.requested),
              },
              {
                field: "ordered",
                headerName: "Ordered",
                width: 85,
                type: "number",
                renderCell: (p) => q(p.row.ordered),
              },
              {
                field: "received",
                headerName: "Received",
                width: 90,
                type: "number",
                renderCell: (p) => q(p.row.received),
              },
              {
                field: "pr_check",
                headerName: "Step 1: PR vs PO",
                width: 190,
                renderCell: (p) => (
                  <Status label={p.row.pr_check} tone={p.row.pr_tone} />
                ),
              },
              {
                field: "receipt_check",
                headerName: "Step 2: PO vs Receipt",
                width: 210,
                renderCell: (p) => (
                  <Status
                    label={p.row.receipt_check}
                    tone={p.row.receipt_tone}
                  />
                ),
              },
              {
                field: "invoice_check",
                headerName: "Invoice (later)",
                width: 160,
                renderCell: (p) => (
                  <Tooltip
                    title={`Invoiced quantity in Odoo: ${q(p.row.invoiced)}. Full check comes with the invoice use case.`}
                  >
                    <span>
                      <Status
                        label={p.row.invoice_check}
                        tone={p.row.invoice_tone}
                      />
                    </span>
                  </Tooltip>
                ),
              },
              {
                field: "overall",
                headerName: "Result",
                width: 150,
                renderCell: (p) => (
                  <Status label={p.row.overall} tone={p.row.overall_tone} />
                ),
              },
            ]}
          />
        </Box>
      </SectionCard>
    </Stack>
  );
}
