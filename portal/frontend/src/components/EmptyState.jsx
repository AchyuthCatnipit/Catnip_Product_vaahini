import { Box, Card, Skeleton, Typography } from "@mui/material";
import InboxIcon from "@mui/icons-material/Inbox";

// Friendly "nothing here" message with an icon - for tables, lists and panels
export default function EmptyState({
  icon,
  title = "Nothing here yet",
  text,
  action,
}) {
  return (
    <Box
      sx={{
        height: "100%",
        minHeight: 160,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: 1,
        p: 3,
        textAlign: "center",
      }}
    >
      <Box
        sx={{
          width: 64,
          height: 64,
          borderRadius: "50%",
          display: "grid",
          placeItems: "center",
          bgcolor: "rgba(164, 255, 26, 0.08)",
          border: "1px solid rgba(95, 211, 74, 0.28)",
          color: "#A4FF1A",
          "& svg": { fontSize: 32 },
        }}
      >
        {icon || <InboxIcon />}
      </Box>
      <Typography fontWeight={700}>{title}</Typography>
      {text && (
        <Typography
          variant="body2"
          color="text.secondary"
          sx={{ maxWidth: 360 }}
        >
          {text}
        </Typography>
      )}
      {action}
    </Box>
  );
}

// Used automatically by every DataGrid (set in theme.js)
export function GridEmpty() {
  return (
    <EmptyState
      title="No records found"
      text="Try another tab, filter or search."
    />
  );
}

// Placeholder cards while the Dashboard loads for the first time
export function CardsSkeleton({ sections = 4, tiles = 3 }) {
  return (
    <Box
      sx={{
        display: "grid",
        gap: 3,
        gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))",
      }}
    >
      {Array.from({ length: sections }).map((_, s) => (
        <Card key={s} sx={{ overflow: "hidden" }}>
          <Skeleton
            variant="rectangular"
            height={84}
            sx={{ bgcolor: "rgba(95, 211, 74, 0.18)" }}
          />
          <Box sx={{ p: 3, display: "grid", gap: 3 }}>
            {Array.from({ length: tiles }).map((__, t) => (
              <Skeleton
                key={t}
                variant="rounded"
                height={150}
                sx={{ borderRadius: 6 }}
              />
            ))}
          </Box>
        </Card>
      ))}
    </Box>
  );
}
