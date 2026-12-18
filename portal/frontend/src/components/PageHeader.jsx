import { useState } from "react";
import { Link as RouterLink, useLocation } from "react-router-dom";
import {
  Box,
  Breadcrumbs,
  Button,
  CircularProgress,
  Link,
  Stack,
  Typography,
} from "@mui/material";
import HomeIcon from "@mui/icons-material/Home";
import RefreshIcon from "@mui/icons-material/Refresh";
import NavigateNextIcon from "@mui/icons-material/NavigateNext";
import { SANMAR } from "../theme";

const SECTIONS = {
  dashboard: ["Operations", "Dashboard"],
  purchase: ["Operations", "Purchase"],
  inventory: ["Operations", "Inventory"],
  activity: ["Operations", "Activity"],
  triggers: ["Automation", "Triggers"],
  users: ["Admin", "Users"],
  audit: ["Admin", "Audit Log"],
  profile: ["Account", "My Profile"],
  "change-password": ["Account", "Change Password"],
};

export default function PageHeader({ title, subtitle, onRefresh, actions }) {
  const { pathname } = useLocation();
  const [section, page] = SECTIONS[pathname.split("/")[1]] || ["", title];
  const [busy, setBusy] = useState(false);
  const [at, setAt] = useState(new Date());

  const refresh = async () => {
    setBusy(true);
    try {
      await onRefresh?.();
    } finally {
      setBusy(false);
      setAt(new Date());
    }
  };

  return (
    <Box
      sx={{
        display: "flex",
        alignItems: "flex-end",
        gap: 2,
        flexWrap: "wrap",
        pb: 2,
        mb: 1,
        borderBottom: `1px solid ${SANMAR.border}`,
      }}
    >
      <Box sx={{ flexGrow: 1, minWidth: 0 }}>
        <Breadcrumbs
          separator={<NavigateNextIcon fontSize="small" />}
          sx={{ mb: 0.5 }}
        >
          <Link
            component={RouterLink}
            to="/dashboard"
            underline="hover"
            color="text.secondary"
            sx={{
              display: "flex",
              alignItems: "center",
              gap: 0.5,
              fontSize: "0.9rem",
            }}
          >
            <HomeIcon sx={{ fontSize: 18 }} /> Home
          </Link>
          {section && (
            <Typography color="text.secondary" sx={{ fontSize: "0.9rem" }}>
              {section}
            </Typography>
          )}
          <Typography
            color="primary.main"
            fontWeight={700}
            sx={{ fontSize: "0.9rem" }}
          >
            {page}
          </Typography>
        </Breadcrumbs>
        <Typography variant="h4" sx={{ fontWeight: 800, lineHeight: 1.15 }}>
          {title}
        </Typography>
        {subtitle && (
          <Typography color="text.secondary" sx={{ mt: 0.5 }}>
            {subtitle}
          </Typography>
        )}
      </Box>
      <Stack
        direction="row"
        spacing={1.5}
        sx={{ alignItems: "center", flexWrap: "wrap" }}
      >
        {actions}
        {onRefresh && (
          <>
            <Typography variant="body2" color="text.secondary">
              Updated{" "}
              {at.toLocaleTimeString("en-IN", {
                hour: "2-digit",
                minute: "2-digit",
              })}
            </Typography>
            <Button
              variant="outlined"
              onClick={refresh}
              disabled={busy}
              startIcon={
                busy ? <CircularProgress size={16} /> : <RefreshIcon />
              }
            >
              Refresh
            </Button>
          </>
        )}
      </Stack>
    </Box>
  );
}
