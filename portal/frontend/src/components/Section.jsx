import { Box, Card, Typography } from "@mui/material";
import { SANMAR } from "../theme";

// Compact card with a thin header line (title left, optional action right)
export function SectionCard({ title, action, children, sx }) {
  return (
    <Card
      sx={{
        overflow: "hidden",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        ...sx,
      }}
    >
      {(title || action) && (
        <Box
          sx={{
            px: 2,
            py: 1,
            display: "flex",
            alignItems: "center",
            gap: 1,
            borderBottom: `1px solid ${SANMAR.border}`,
            minHeight: 44,
          }}
        >
          <Box
            sx={{
              width: 4,
              height: 16,
              borderRadius: 1,
              bgcolor: "success.main",
              flexShrink: 0,
            }}
          />
          <Typography sx={{ fontWeight: 700, fontSize: "1rem", flexGrow: 1 }}>
            {title}
          </Typography>
          {action}
        </Box>
      )}
      <Box
        sx={{
          p: 1.5,
          display: "flex",
          flexDirection: "column",
          gap: 1.5,
          flexGrow: 1,
          minHeight: 0,
        }}
      >
        {children}
      </Box>
    </Card>
  );
}

const TONE = { good: SANMAR.green, warn: "#FFB020", danger: "#FF5A5A" };

// Compact KPI tile: small label on top, number below, coloured accent on the left
export function StatTile({ label, value, tone, hint, onClick }) {
  const colour = TONE[tone];
  return (
    <Box
      onClick={onClick}
      sx={{
        position: "relative",
        border: `1px solid ${SANMAR.border}`,
        borderRadius: 2,
        bgcolor: "background.paper",
        pl: 2,
        pr: 1.5,
        py: 1.25,
        minHeight: 72,
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        overflow: "hidden",
        cursor: onClick ? "pointer" : "default",
        transition: "border-color .15s, transform .15s",
        "&:hover": onClick
          ? { borderColor: SANMAR.green, transform: "translateY(-1px)" }
          : {},
        "&::before": {
          content: '""',
          position: "absolute",
          left: 0,
          top: 0,
          bottom: 0,
          width: 3,
          bgcolor: colour || SANMAR.border,
        },
      }}
    >
      <Typography
        variant="caption"
        sx={{
          color: "text.secondary",
          fontWeight: 600,
          letterSpacing: 0.3,
          textTransform: "uppercase",
          lineHeight: 1.3,
        }}
        noWrap
        title={typeof label === "string" ? label : undefined}
      >
        {label}
      </Typography>
      <Typography
        sx={{
          fontSize: "1.45rem",
          fontWeight: 800,
          lineHeight: 1.25,
          color: colour || "text.primary",
        }}
        noWrap
        title={typeof value === "string" ? value : undefined}
      >
        {value}
      </Typography>
      {hint && (
        <Typography
          variant="caption"
          color="text.secondary"
          noWrap
          sx={{ lineHeight: 1.3 }}
        >
          {hint}
        </Typography>
      )}
    </Box>
  );
}
