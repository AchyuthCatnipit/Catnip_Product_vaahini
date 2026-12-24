import { useEffect, useState } from "react";
import {
  Alert,
  Box,
  Button,
  Chip,
  InputAdornment,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from "@mui/material";
import SearchIcon from "@mui/icons-material/Search";
import RefreshIcon from "@mui/icons-material/Refresh";
import DataGrid from '../components/AppGrid';
import api, { errorText } from "../api";
import { dt } from "../utils/format";
import PageHeader from "../components/PageHeader";

const CAT_COLOR = {
  Login: "info",
  Users: "primary",
  Password: "warning",
  "UC1 Approval": "success",
  "UC2 Warehouse": "success",
  "Low-stock Order": "success",
  Task: "default",
};

export default function AuditPage() {
  const [rows, setRows] = useState([]);
  const [categories, setCategories] = useState([]);
  const [search, setSearch] = useState("");
  const [category, setCategory] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const load = async () => {
    setLoading(true);
    try {
      const r = await api.get("/audit", {
        params: {
          search: search || undefined,
          category: category || undefined,
        },
      });
      setRows(r.data.rows.map((x, i) => ({ id: i, ...x })));
      setCategories(r.data.categories);
      setError("");
    } catch (e) {
      setError(errorText(e));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const t = setTimeout(load, 300);
    return () => clearTimeout(t);
  }, [search, category]);

  const failed = rows.filter((r) => !r.ok).length;

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Audit Log"
        subtitle="Who did what, when - logins, user changes, passwords and every approval"
        onRefresh={load}
      />
      {error && <Alert severity="error">{error}</Alert>}
      <Stack
        direction="row"
        sx={{ flexWrap: "wrap", gap: 2, alignItems: "center" }}
      >
        <TextField
          size="small"
          placeholder="Search user, action, PO, challan..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          sx={{ minWidth: 320 }}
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
        <TextField
          size="small"
          select
          label="Category"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          sx={{ minWidth: 200 }}
        >
          <MenuItem value="">All</MenuItem>
          {categories.map((c) => (
            <MenuItem key={c} value={c}>
              {c}
            </MenuItem>
          ))}
        </TextField>
        <Button variant="outlined" startIcon={<RefreshIcon />} onClick={load}>
          Refresh
        </Button>
        <Typography color="text.secondary">
          {rows.length} event(s)
          {failed > 0 && (
            <>
              {" "}
              · <b style={{ color: "#F44336" }}>{failed} failed</b>
            </>
          )}
        </Typography>
      </Stack>
      <Box sx={{ height: 640 }}>
        <DataGrid
          rows={rows}
          loading={loading}
          disableRowSelectionOnClick
          density="compact"
          getRowClassName={(p) => (p.row.ok ? "" : "failed")}
          sx={{ "& .failed": { bgcolor: "rgba(244, 67, 54, 0.10)" } }}
          initialState={{ pagination: { paginationModel: { pageSize: 50 } } }}
          pageSizeOptions={[25, 50, 100]}
          columns={[
            {
              field: "at",
              headerName: "When",
              width: 175,
              renderCell: (p) => dt(p.row.at),
            },
            { field: "user", headerName: "User", width: 230 },
            {
              field: "category",
              headerName: "Category",
              width: 160,
              renderCell: (p) => (
                <Chip
                  size="small"
                  variant="outlined"
                  color={CAT_COLOR[p.row.category] || "default"}
                  label={p.row.category}
                />
              ),
            },
            {
              field: "action",
              headerName: "Action",
              width: 210,
              renderCell: (p) => (
                <Typography
                  variant="body2"
                  sx={{
                    color: p.row.ok ? "text.primary" : "error.main",
                    fontWeight: p.row.ok ? 400 : 700,
                  }}
                >
                  {p.row.action}
                </Typography>
              ),
            },
            { field: "detail", headerName: "Detail", flex: 1, minWidth: 300 },
            { field: "ip", headerName: "IP", width: 120 },
          ]}
        />
      </Box>
    </Stack>
  );
}
