import { Box, Card, Typography } from "@mui/material";
import { SANMAR } from "../theme";

// Card with a green header bar - like "Plant", "Gate", "Weigh Bridge" in Sanmar
export function SectionCard({ title, children }) {
  return (
    <Card sx={{ overflow: "hidden", height: "100%" }}>
      <Box
        sx={{
          bgcolor: "success.main",
          color: "success.contrastText",
          py: 1.5,
          textAlign: "center",
        }}
      >
        <Typography variant="h6" fontWeight={700}>
          {title}
        </Typography>
      </Box>
      <Box sx={{ p: 2, display: "flex", flexDirection: "column", gap: 2 }}>
        {children}
      </Box>
    </Card>
  );
}

// Inner tile: label on the left, big number on the right
export function StatTile({ label, value, tone, onClick }) {
  const colour =
    { warn: "#FFB020", danger: "#FF5A5A", good: SANMAR.green }[tone] ||
    "text.primary";
  return (
    <Box
      onClick={onClick}
      sx={{
        border: `1px solid ${SANMAR.border}`,
        borderRadius: 3,
        px: 2.5,
        py: 3,
        minHeight: 110,
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: 2,
        cursor: onClick ? "pointer" : "default",
        "&:hover": onClick ? { borderColor: SANMAR.green } : {},
      }}
    >
      <Typography fontWeight={600} fontSize="1.1rem">
        {label}
      </Typography>
      <Typography variant="h4" sx={{ color: colour }}>
        {value}
      </Typography>
    </Box>
  );
}
