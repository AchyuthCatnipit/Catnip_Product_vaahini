import {
  Box,
  Stack,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from "@mui/material";
import EventIcon from "@mui/icons-material/Event";

const iso = (d) =>
  `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

// Turns the chosen period into ?date_from=&date_to= for the API ({} = All time)
export function periodParams(p) {
  const today = new Date();
  const t = iso(today);
  if (p.key === "today") return { date_from: t, date_to: t };
  if (p.key === "week") {
    const m = new Date(today);
    m.setDate(today.getDate() - ((today.getDay() + 6) % 7)); // Monday
    return { date_from: iso(m), date_to: t };
  }
  if (p.key === "month")
    return {
      date_from: iso(new Date(today.getFullYear(), today.getMonth(), 1)),
      date_to: t,
    };
  if (p.key === "last30") {
    const s = new Date(today);
    s.setDate(today.getDate() - 29);
    return { date_from: iso(s), date_to: t };
  }
  if (p.key === "custom" && p.from && p.to)
    return { date_from: p.from, date_to: p.to };
  return {};
}

export default function PeriodBar({ value, onChange }) {
  const set = (patch) => onChange({ ...value, ...patch });
  return (
    <Box
      sx={{
        display: "flex",
        alignItems: "center",
        gap: 2,
        flexWrap: "wrap",
        mb: 1,
      }}
    >
      <EventIcon sx={{ color: "text.secondary" }} />
      <ToggleButtonGroup
        exclusive
        size="small"
        color="primary"
        value={value.key}
        onChange={(_, k) => k && set({ key: k })}
        sx={{ flexWrap: "wrap" }}
      >
        <ToggleButton value="today">Today</ToggleButton>
        <ToggleButton value="week">This week</ToggleButton>
        <ToggleButton value="month">This month</ToggleButton>
        <ToggleButton value="last30">Last 30 days</ToggleButton>
        <ToggleButton value="all">All time</ToggleButton>
        <ToggleButton value="custom">Custom</ToggleButton>
      </ToggleButtonGroup>
      {value.key === "custom" && (
        <Stack direction="row" spacing={1} sx={{ alignItems: "center" }}>
          <TextField
            size="small"
            type="date"
            label="From"
            value={value.from || ""}
            onChange={(e) => set({ from: e.target.value })}
            slotProps={{ inputLabel: { shrink: true } }}
          />
          <TextField
            size="small"
            type="date"
            label="To"
            value={value.to || ""}
            onChange={(e) => set({ to: e.target.value })}
            slotProps={{ inputLabel: { shrink: true } }}
          />
        </Stack>
      )}
      <Typography variant="body2" color="text.secondary">
        RFQs, POs, spend, receipts and challans follow the period · open
        receipts, late deliveries, stock and tasks always show now
      </Typography>
    </Box>
  );
}
