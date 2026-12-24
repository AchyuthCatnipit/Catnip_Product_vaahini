import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Alert,
  Autocomplete,
  Box,
  Button,
  Card,
  Chip,
  CircularProgress,
  IconButton,
  MenuItem,
  Stack,
  Tab,
  Tabs,
  TextField,
  Tooltip,
  Typography,
} from "@mui/material";
import AddIcon from "@mui/icons-material/Add";
import DeleteIcon from "@mui/icons-material/Delete";
import FactCheckIcon from "@mui/icons-material/FactCheck";
import SendIcon from "@mui/icons-material/Send";
import UploadFileIcon from "@mui/icons-material/UploadFile";
import DownloadIcon from "@mui/icons-material/Download";
import CheckCircleIcon from "@mui/icons-material/CheckCircle";
import ErrorIcon from "@mui/icons-material/Error";
import DataGrid from '../components/AppGrid';
import api, { errorText } from "../api";
import { useAuth } from "../auth/AuthContext";
import PageHeader from "../components/PageHeader";
import DetailActions from "../components/DetailActions";
import { SectionCard } from "../components/Section";
import { dt, num } from "../utils/format";

const DEPARTMENTS = [
  "Admin",
  "Packing",
  "Production",
  "Maintenance",
  "Stores",
  "Quality",
  "Dispatch",
];
const blank = () => ({
  key: crypto.randomUUID(),
  product_code: "",
  quantity: "",
  required_by: "",
  preferred_supplier: "",
  remarks: "",
});
const plus = (days) => {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return d.toISOString().slice(0, 10);
};

// White calendar icon on the dark theme
// Green calendar icon on the dark theme
const CAL_ICON =
  "url(\"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'><path fill='%235FD34A' d='M19 4h-1V2h-2v2H8V2H6v2H5c-1.11 0-2 .9-2 2v14c0 1.1.89 2 2 2h14c1.1 0 2-.9 2-2V6c0-1.1-.9-2-2-2zm0 16H5V10h14v10zm0-12H5V6h14v2zM7 12h5v5H7z'/></svg>\")";
const dateSx = {
  "& input": { colorScheme: "dark" },
  "& input::-webkit-calendar-picker-indicator": {
    backgroundImage: CAL_ICON,
    backgroundSize: "22px 22px",
    backgroundRepeat: "no-repeat",
    backgroundPosition: "center",
    width: 22,
    height: 22,
    cursor: "pointer",
    filter: "none",
    opacity: 1,
  },
};

function CheckResults({ results }) {
  if (!results?.length) return null;
  const good = results.filter((r) => r.ok).length;
  const bad = results.length - good;
  return (
    <Box>
      <Typography sx={{ mb: 1 }}>
        <b style={{ color: "#5FD34A" }}>{good} valid</b> ·{" "}
        <b style={{ color: bad ? "#F44336" : undefined }}>
          {bad} with problems
        </b>
        {bad > 0 &&
          " - only valid rows are sent; fix the others or remove them"}
      </Typography>
      <Stack spacing={1}>
        {results.map((r, i) => (
          <Card
            key={i}
            sx={{
              p: 1.5,
              borderLeft: `4px solid ${r.ok ? "#5FD34A" : "#F44336"}`,
            }}
          >
            <Box
              sx={{
                display: "flex",
                alignItems: "center",
                gap: 1,
                flexWrap: "wrap",
              }}
            >
              {r.ok ? (
                <CheckCircleIcon sx={{ color: "#5FD34A" }} />
              ) : (
                <ErrorIcon sx={{ color: "#F44336" }} />
              )}
              <Typography sx={{ fontWeight: 700 }}>
                {r.product_code || "(no product)"}{" "}
                {r.product_name && `· ${r.product_name}`}
              </Typography>
              <Typography color="text.secondary">
                × {r.quantity ?? "-"} · by {r.required_by || "-"}
                {r.preferred_supplier && ` · ${r.preferred_supplier}`}
              </Typography>
            </Box>
            {!r.ok && (
              <Typography variant="body2" sx={{ color: "#F44336", mt: 0.5 }}>
                {r.issues.join(" · ")}
              </Typography>
            )}
          </Card>
        ))}
      </Stack>
    </Box>
  );
}

export default function NewRequestPage() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const fileRef = useRef(null);
  const [tab, setTab] = useState("form");
  const [products, setProducts] = useState([]);
  const [department, setDepartment] = useState("");
  const [requestedBy, setRequestedBy] = useState(user?.full_name || "");
  const [rows, setRows] = useState([blank()]);
  const [results, setResults] = useState(null);
  const [uploaded, setUploaded] = useState(null);
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState(null);
  const [history, setHistory] = useState([]);

  const loadHistory = () =>
    api
      .get("/requests/history")
      .then((r) => setHistory(r.data))
      .catch(() => {});
  useEffect(() => {
    api
      .get("/requests/options")
      .then((r) => setProducts(r.data.products))
      .catch((e) => setMsg({ type: "error", text: errorText(e) }));
    loadHistory();
  }, []);
  useEffect(() => {
    if (!requestedBy && user?.full_name) setRequestedBy(user.full_name);
  }, [user]); // eslint-disable-line

  const setRow = (key, patch) => {
    setRows((prev) =>
      prev.map((r) => (r.key === key ? { ...r, ...patch } : r)),
    );
    setResults(null);
  };
  const removeRow = (key) => {
    setRows((prev) => prev.filter((r) => r.key !== key));
    setResults(null);
  };
  const formRows = () =>
    rows.map(({ key, ...r }) => ({
      ...r,
      department,
      requested_by: requestedBy,
      quantity: r.quantity === "" ? null : Number(r.quantity),
    }));

  const run = async (name, fn) => {
    setBusy(name);
    setMsg(null);
    try {
      await fn();
    } catch (e) {
      setMsg({ type: "error", text: errorText(e) });
    } finally {
      setBusy("");
    }
  };

  const check = () =>
    run("check", async () =>
      setResults(
        (await api.post("/requests/validate", { rows: formRows() })).data,
      ),
    );

  const submit = (list) =>
    run("submit", async () => {
      const r = await api.post("/requests/submit", { rows: list });
      setResults(r.data.rows);
      setMsg({
        type: "success",
        text:
          `${r.data.submitted} request(s) sent as ${r.data.batch}${r.data.skipped ? ` (${r.data.skipped} skipped)` : ""}. ` +
          'The UC1 bot is creating and emailing the RFQs now - watch 📢 for "RFQ emailed".',
      });
      setRows([blank()]);
      setUploaded(null);
      setTimeout(loadHistory, 1500);
      setTimeout(loadHistory, 30000);
    });

  const upload = (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    run("upload", async () => {
      const form = new FormData();
      form.append("file", file);
      const r = await api.post("/requests/upload", form);
      setUploaded(r.data);
      setResults(r.data);
    });
  };

  const template = () =>
    run("template", async () => {
      const r = await api.get("/requests/template", { responseType: "blob" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(r.data);
      a.download = "VAAHINI-purchase-request-template.xlsx";
      a.click();
      URL.revokeObjectURL(a.href);
    });

  const filled = rows.filter(
    (r) => r.product_code && r.quantity && r.required_by,
  );

  return (
    <Stack spacing={2}>
      <PageHeader
        title="New Purchase Request"
        subtitle="Ask for materials - the UC1 bot creates and emails the RFQs"
        onRefresh={loadHistory}
        actions={<DetailActions backTo="/purchase" />}
      />
      {msg && (
        <Alert severity={msg.type} onClose={() => setMsg(null)}>
          {msg.text}
        </Alert>
      )}

      <Card sx={{ px: 1 }}>
        <Tabs
          value={tab}
          onChange={(_, v) => {
            setTab(v);
            setResults(null);
          }}
          textColor="primary"
          indicatorColor="primary"
        >
          <Tab value="form" label="Fill a form" sx={{ fontWeight: 700 }} />
          <Tab value="excel" label="Upload Excel" sx={{ fontWeight: 700 }} />
        </Tabs>
      </Card>

      {tab === "form" && (
        <SectionCard title="Requests">
          <Stack spacing={2}>
            <Box
              sx={{
                display: "grid",
                gap: 2,
                gridTemplateColumns: { xs: "1fr", md: "1fr 1fr" },
              }}
            >
              <Autocomplete
                freeSolo
                options={DEPARTMENTS}
                inputValue={department}
                onInputChange={(_, v) => setDepartment(v)}
                renderInput={(p) => <TextField {...p} label="Department" />}
              />
              <TextField
                label="Requested by"
                value={requestedBy}
                onChange={(e) => setRequestedBy(e.target.value)}
              />
            </Box>

            {rows.map((r, i) => {
              const product =
                products.find((p) => p.code === r.product_code) || null;
              return (
                <Card key={r.key} sx={{ p: 2 }}>
                  <Box
                    sx={{
                      display: "grid",
                      gap: 1.5,
                      alignItems: "center",
                      gridTemplateColumns: {
                        xs: "1fr",
                        md: "2fr 110px 180px 1.6fr 1.3fr auto",
                      },
                    }}
                  >
                    <Autocomplete
                      options={products}
                      value={product}
                      getOptionLabel={(p) => `[${p.code}] ${p.name}`}
                      isOptionEqualToValue={(a, b) => a.code === b.code}
                      onChange={(_, p) =>
                        setRow(r.key, {
                          product_code: p?.code || "",
                          preferred_supplier: "",
                        })
                      }
                      renderOption={(props, p) => {
                        const { key, ...rest } = props;
                        return (
                          <li key={p.code} {...rest}>
                            <Box>
                              <Typography sx={{ fontWeight: 600 }}>
                                [{p.code}] {p.name}
                              </Typography>
                              <Typography
                                variant="caption"
                                color="text.secondary"
                              >
                                On hand {num(p.on_hand)} · {p.vendors.length}{" "}
                                vendor(s)
                              </Typography>
                            </Box>
                          </li>
                        );
                      }}
                      renderInput={(p) => (
                        <TextField {...p} label={`Product ${i + 1}`} />
                      )}
                    />

                    <TextField
                      label="Quantity"
                      type="number"
                      value={r.quantity}
                      slotProps={{ htmlInput: { min: 1 } }}
                      onChange={(e) =>
                        setRow(r.key, { quantity: e.target.value })
                      }
                    />

                    <TextField
                      label="Required by"
                      type="date"
                      value={r.required_by}
                      sx={dateSx}
                      slotProps={{
                        inputLabel: { shrink: true },
                        htmlInput: { min: plus(0) },
                      }}
                      onChange={(e) =>
                        setRow(r.key, { required_by: e.target.value })
                      }
                    />

                    <TextField
                      select
                      label="Preferred vendor"
                      value={r.preferred_supplier}
                      disabled={!product}
                      slotProps={{
                        inputLabel: { shrink: true },
                        select: {
                          displayEmpty: true,
                          renderValue: (v) =>
                            v ||
                            (product
                              ? "Any vendor (AI compares)"
                              : "Pick a product first"),
                        },
                      }}
                      onChange={(e) =>
                        setRow(r.key, { preferred_supplier: e.target.value })
                      }
                    >
                      <MenuItem value="">
                        Any vendor (AI compares quotes)
                      </MenuItem>
                      {(product?.vendors || []).map((v) => (
                        <MenuItem key={v} value={v}>
                          {v}
                        </MenuItem>
                      ))}
                    </TextField>

                    <TextField
                      label="Remarks"
                      value={r.remarks}
                      onChange={(e) =>
                        setRow(r.key, { remarks: e.target.value })
                      }
                    />

                    <Tooltip title="Remove row">
                      <span>
                        <IconButton
                          color="error"
                          disabled={rows.length === 1}
                          onClick={() => removeRow(r.key)}
                        >
                          <DeleteIcon />
                        </IconButton>
                      </span>
                    </Tooltip>
                  </Box>
                </Card>
              );
            })}

            <Box sx={{ display: "flex", gap: 1, flexWrap: "wrap" }}>
              <Button
                startIcon={<AddIcon />}
                onClick={() => setRows((prev) => [...prev, blank()])}
              >
                Add another product
              </Button>
              <Box sx={{ flexGrow: 1 }} />
              <Button
                variant="outlined"
                startIcon={
                  busy === "check" ? (
                    <CircularProgress size={16} />
                  ) : (
                    <FactCheckIcon />
                  )
                }
                disabled={!filled.length || !!busy}
                onClick={check}
              >
                Check
              </Button>
              <Button
                variant="contained"
                startIcon={
                  busy === "submit" ? (
                    <CircularProgress size={16} />
                  ) : (
                    <SendIcon />
                  )
                }
                disabled={!filled.length || !!busy}
                onClick={() => submit(formRows())}
              >
                Submit request
              </Button>
            </Box>
            <CheckResults results={results} />
          </Stack>
        </SectionCard>
      )}

      {tab === "excel" && (
        <SectionCard title="Upload Excel">
          <Stack spacing={2}>
            <Typography color="text.secondary">
              Use the template columns: Department, Requested By, Product Code,
              Quantity, Preferred Supplier, Required By (YYYY-MM-DD), Remarks.
              The Request ID is filled automatically.
            </Typography>
            <Box sx={{ display: "flex", gap: 1, flexWrap: "wrap" }}>
              <Button
                variant="outlined"
                startIcon={<DownloadIcon />}
                onClick={template}
                disabled={!!busy}
              >
                Download template
              </Button>
              <input
                ref={fileRef}
                type="file"
                hidden
                accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                onChange={upload}
              />
              <Button
                variant="contained"
                startIcon={
                  busy === "upload" ? (
                    <CircularProgress size={16} />
                  ) : (
                    <UploadFileIcon />
                  )
                }
                onClick={() => fileRef.current?.click()}
                disabled={!!busy}
              >
                Choose Excel file
              </Button>
              <Box sx={{ flexGrow: 1 }} />
              <Button
                variant="contained"
                startIcon={
                  busy === "submit" ? (
                    <CircularProgress size={16} />
                  ) : (
                    <SendIcon />
                  )
                }
                disabled={!uploaded?.some((r) => r.ok) || !!busy}
                onClick={() =>
                  submit(uploaded.map(({ ok, issues, ...r }) => r))
                }
              >
                Submit {uploaded ? uploaded.filter((r) => r.ok).length : 0}{" "}
                valid request(s)
              </Button>
            </Box>
            <CheckResults results={results} />
          </Stack>
        </SectionCard>
      )}

      <SectionCard title="Request History">
        <Box sx={{ height: 380 }}>
          <DataGrid
            rows={history.map((h) => ({ id: h.batch, ...h }))}
            density="compact"
            disableRowSelectionOnClick
            getRowHeight={() => "auto"}
            columns={[
              {
                field: "at",
                headerName: "Submitted",
                width: 170,
                renderCell: (p) => dt(p.row.at),
              },
              { field: "by", headerName: "By", width: 150 },
              { field: "batch", headerName: "Batch", width: 190 },
              {
                field: "items",
                headerName: "Products",
                flex: 1,
                minWidth: 220,
                valueGetter: (v) => (v || []).join(", "),
              },
              {
                field: "rfqs",
                headerName: "RFQs created",
                flex: 1,
                minWidth: 240,
                sortable: false,
                valueGetter: (v) => (v || []).map((x) => x.name).join(", "),
                renderCell: (p) => (
                  <Stack
                    direction="row"
                    sx={{ flexWrap: "wrap", gap: 0.5, py: 0.5 }}
                  >
                    {p.row.rfqs.length === 0 ? (
                      <Typography variant="body2" color="text.secondary">
                        Waiting for the bot...
                      </Typography>
                    ) : (
                      p.row.rfqs.map((x) => (
                        <Chip
                          key={x.id}
                          size="small"
                          variant="outlined"
                          clickable
                          label={`${x.name} · ${x.vendor}`}
                          onClick={() => navigate(`/purchase/order/${x.id}`)}
                        />
                      ))
                    )}
                  </Stack>
                ),
              },
            ]}
          />
        </Box>
      </SectionCard>
    </Stack>
  );
}
