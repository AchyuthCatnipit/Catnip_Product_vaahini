import { Box, Card, CardContent, Typography } from "@mui/material";
import { SANMAR } from "../theme";

export default function AuthShell({ title, subtitle, children }) {
  return (
    <Box
      sx={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        p: 2,
        bgcolor: "background.default",
      }}
    >
      <Card sx={{ width: "100%", maxWidth: 520 }}>
        <CardContent sx={{ p: { xs: 3, sm: 5 } }}>
          <Box
            sx={{
              width: 72,
              height: 6,
              borderRadius: 3,
              bgcolor: SANMAR.lime,
              mb: 4,
            }}
          />
          <Typography variant="h4" fontWeight={800}>
            {title}
          </Typography>
          {subtitle && (
            <Typography color="text.secondary" sx={{ mt: 0.5, mb: 3 }}>
              {subtitle}
            </Typography>
          )}
          {children}
        </CardContent>
      </Card>
    </Box>
  );
}
