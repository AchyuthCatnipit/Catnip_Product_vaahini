import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import {
  Alert,
  Box,
  Button,
  Card,
  Chip,
  Dialog,
  DialogContent,
  DialogTitle,
  IconButton,
  InputAdornment,
  Stack,
  Tab,
  Tabs,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import SearchIcon from "@mui/icons-material/Search";
import CloseIcon from "@mui/icons-material/Close";
import AddIcon from "@mui/icons-material/Add";
import EmojiEventsIcon from "@mui/icons-material/EmojiEvents";
import DataGrid from "../components/AppGrid";
import api, { errorText } from "../api";
import { SANMAR } from "../theme";
import OrderDialog from "../components/OrderDialog";
import { PoStatus, ReceiptStatus, billingLabel } from "../components/Chips";
import { d, dt, inr, num } from "../utils/format";
import PageHeader from "../components/PageHeader";
import { useAuth } from "../auth/AuthContext";
import { can } from "../auth/permissions";

const TABS = [
  { key: "rfq", label: "Requests for Quotation" },
  { key: "po", label: "Purchase Orders" },
  { key: "cancel", label: "Cancelled" },
  { key: "all", label: "All" },
  { key: "vendors", label: "Vendors" },
];
const TAB_LABEL = Object.fromEntries(TABS.map((t) => [t.key, t.label]));

const ORDER_COLUMNS = [
  { field: "reference", headerName: "Reference", width: 100 },
  { field: "vendor", headerName: "Vendor", flex: 1.3, minWidth: 180 },
  {
    field: "products",
    headerName: "Products",
    flex: 1.6,
    minWidth: 280,
    sortable: false,
    valueGetter: (v, row) =>
      (row.products || [])
        .map((p) => `${p.code} ${p.name} x ${p.qty}`)
        .join(", "),
    renderCell: (p) => {
      const list = p.row.products || [];
      if (!list.length) return "-";
      return (
        <Tooltip
          arrow
          title={
            <Box sx={{ whiteSpace: "pre-line" }}>
              {list
                .map((x) => `${x.code} ${x.name} × ${num(x.qty)}`)
                .join("\n")}
            </Box>
          }
        >
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 1,
              height: "100%",
              overflow: "hidden",
            }}
          >
            <Typography variant="body2" noWrap>
              {list[0].name} × {num(list[0].qty)}
            </Typography>
            {list.length > 1 && (
              <Chip
                size="small"
                variant="outlined"
                label={`+${list.length - 1} more`}
              />
            )}
          </Box>
        </Tooltip>
      );
    },
  },
  { field: "source", headerName: "Source", flex: 1, minWidth: 150 },
  {
    field: "order_date",
    headerName: "Order Date",
    width: 165,
    renderCell: (p) => dt(p.row.order_date),
  },
  {
    field: "confirmed_on",
    headerName: "Confirmed On",
    width: 165,
    renderCell: (p) => (p.row.confirmed_on ? dt(p.row.confirmed_on) : "-"),
  },
  {
    field: "expected_arrival",
    headerName: "Expected Arrival",
    width: 130,
    renderCell: (p) => d(p.row.expected_arrival),
  },
  { field: "buyer", headerName: "Buyer", width: 130 },
  {
    field: "state",
    headerName: "Status",
    width: 140,
    renderCell: (p) => <PoStatus state={p.row.state} />,
  },
  {
    field: "receipt_status",
    headerName: "Receipt",
    width: 160,
    renderCell: (p) => <ReceiptStatus value={p.row.receipt_status} />,
  },
  {
    field: "billing_status",
    headerName: "Billing",
    width: 120,
    renderCell: (p) => billingLabel(p.row.billing_status),
  },
  {
    field: "untaxed",
    headerName: "Untaxed",
    width: 120,
    type: "number",
    renderCell: (p) => inr(p.row.untaxed),
  },
  {
    field: "tax",
    headerName: "Tax",
    width: 110,
    type: "number",
    renderCell: (p) => inr(p.row.tax),
  },
  {
    field: "total",
    headerName: "Total",
    width: 130,
    type: "number",
    renderCell: (p) => inr(p.row.total),
  },
];

export default function PurchasePage() {
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const tab = params.get("tab") || "po";
  const [search, setSearch] = useState(params.get("q") || "");
  const [rows, setRows] = useState([]);
  const [vendors, setVendors] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [openId, setOpenId] = useState(null);
  const [vendor, setVendor] = useState(null);
  const [elsewhere, setElsewhere] = useState(0); // matches in other tabs when this tab has none
  const [reload, setReload] = useState(0); // bumped by the Refresh button

  useEffect(() => {
    const timer = setTimeout(async () => {
      setLoading(true);
      setError("");
      setElsewhere(0);
      try {
        if (tab === "vendors") {
          const r = await api.get("/purchase/vendors");
          setVendors(r.data);
        } else {
          const r = await api.get("/purchase/orders", {
            params: {
              state: tab === "all" ? undefined : tab,
              search: search || undefined,
            },
          });
          setRows(r.data);
          // Nothing here? Look in every state so the user knows where it is.
          if (search && tab !== "all" && r.data.length === 0) {
            const all = await api.get("/purchase/orders", {
              params: { search },
            });
            setElsewhere(all.data.length);
          }
        }
      } catch (e) {
        setError(errorText(e));
      } finally {
        setLoading(false);
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [tab, search, reload]);

  const total = rows.reduce((s, r) => s + r.total, 0);
  const showInAll = () =>
    setParams({ tab: "all", ...(search ? { q: search } : {}) });

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Purchase"
        subtitle="RFQs, purchase orders and vendors - live from the ERP"
        onRefresh={() => setReload((n) => n + 1)}
        actions={
          <Stack direction="row" spacing={1}>
            <Button
              variant="outlined"
              startIcon={<EmojiEventsIcon />}
              onClick={() => navigate("/purchase/vendor-ranking")}
            >
              Vendor ranking
            </Button>
            {can(user, "requests.create") && (
              <Button
                variant="contained"
                startIcon={<AddIcon />}
                onClick={() => navigate("/purchase/new-request")}
              >
                New purchase request
              </Button>
            )}
          </Stack>
        }
      />
      <Card sx={{ px: 1 }}>
        <Tabs
          value={tab}
          onChange={(_, v) =>
            setParams({
              tab: v,
              ...(search && v !== "vendors" ? { q: search } : {}),
            })
          }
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

      {tab !== "vendors" ? (
        <>
          <Box
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 2,
              flexWrap: "wrap",
            }}
          >
            <TextField
              size="small"
              placeholder="Search PO number, vendor, product or source (e.g. gloves, P005, UC1)"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              sx={{ minWidth: 380 }}
              slotProps={{
                input: {
                  startAdornment: (
                    <InputAdornment position="start">
                      <SearchIcon />
                    </InputAdornment>
                  ),
                },
              }}
            />
            <Typography color="text.secondary">
              {rows.length} order(s) &nbsp;·&nbsp; Total{" "}
              <b style={{ color: SANMAR.lime }}>{inr(total)}</b>
            </Typography>
          </Box>

          {elsewhere > 0 && (
            <Alert
              severity="info"
              action={
                <Button color="inherit" size="small" onClick={showInAll}>
                  Show in All
                </Button>
              }
            >
              "{search}" is not in {TAB_LABEL[tab]} - found {elsewhere} in other
              tabs (for example Cancelled).
            </Alert>
          )}

          <Box sx={{ height: 620 }}>
            <DataGrid
              rows={rows}
              columns={ORDER_COLUMNS}
              loading={loading}
              disableRowSelectionOnClick
              onRowClick={(p) => setOpenId(p.row.id)}
              sx={{ "& .MuiDataGrid-row": { cursor: "pointer" } }}
              pageSizeOptions={[10, 25, 50]}
              initialState={{
                pagination: { paginationModel: { pageSize: 25 } },
              }}
            />
          </Box>
        </>
      ) : (
        <Box sx={{ height: 560 }}>
          <DataGrid
            rows={vendors}
            loading={loading}
            disableRowSelectionOnClick
            onRowClick={(p) => navigate(`/purchase/vendor/${p.row.id}`)}
            sx={{ "& .MuiDataGrid-row": { cursor: "pointer" } }}
            columns={[
              { field: "name", headerName: "Vendor", flex: 1.4, minWidth: 200 },
              { field: "email", headerName: "Email", flex: 1.2, minWidth: 180 },
              { field: "phone", headerName: "Phone", width: 150 },
              { field: "city", headerName: "City", width: 120 },
              { field: "state", headerName: "State", width: 150 },
              { field: "gstin", headerName: "GSTIN", width: 170 },
              {
                field: "supplies",
                headerName: "Products",
                width: 100,
                renderCell: (p) => p.row.supplies.length,
              },
            ]}
          />
        </Box>
      )}

      <OrderDialog id={openId} onClose={() => setOpenId(null)} />

      <Dialog
        open={!!vendor}
        onClose={() => setVendor(null)}
        fullWidth
        maxWidth="sm"
        slotProps={{
          paper: {
            sx: {
              border: `1px solid ${SANMAR.border}`,
              bgcolor: "background.default",
            },
          },
        }}
      >
        <DialogTitle sx={{ display: "flex", alignItems: "center" }}>
          <Typography variant="h5" sx={{ flexGrow: 1 }}>
            {vendor?.name}
          </Typography>
          <IconButton onClick={() => setVendor(null)}>
            <CloseIcon />
          </IconButton>
        </DialogTitle>
        <DialogContent dividers>
          <Typography color="text.secondary">
            {vendor?.email} · {vendor?.phone} · {vendor?.city}, {vendor?.state}
          </Typography>
          <Typography variant="h6" sx={{ mt: 2, mb: 1, color: "success.main" }}>
            Products Supplied
          </Typography>
          <Stack spacing={1}>
            {vendor?.supplies.map((s, i) => (
              <Card
                key={i}
                sx={{
                  p: 1.5,
                  display: "flex",
                  justifyContent: "space-between",
                }}
              >
                <Typography sx={{ fontWeight: 600 }}>{s.product}</Typography>
                <Typography>
                  {inr(s.price)} · {s.lead_days} days
                </Typography>
              </Card>
            ))}
          </Stack>
        </DialogContent>
      </Dialog>
    </Stack>
  );
}
