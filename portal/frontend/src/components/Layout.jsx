import { useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import {
  AppBar,
  Box,
  Button,
  Drawer,
  IconButton,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Toolbar,
  Tooltip,
  Typography,
} from "@mui/material";
import MenuIcon from "@mui/icons-material/Menu";
import DashboardIcon from "@mui/icons-material/Dashboard";
import ShoppingCartIcon from "@mui/icons-material/ShoppingCart";
import InventoryIcon from "@mui/icons-material/Inventory2";
import TimelineIcon from "@mui/icons-material/Timeline";
import { useAuth } from "../auth/AuthContext";
import Logo from "./Logo";
import ApprovalCenter from "./ApprovalCenter";
import NotificationBell from './NotificationBell'
import ScheduleIcon from '@mui/icons-material/Schedule'

const WIDTH = 230;
const HEADER = 88;
const MENU = [
  { to: "/dashboard", label: "Dashboard", icon: <DashboardIcon /> },
  { to: "/purchase", label: "Purchase", icon: <ShoppingCartIcon /> },
  { to: "/inventory", label: "Inventory", icon: <InventoryIcon /> },
  { to: "/activity", label: "Activity", icon: <TimelineIcon /> },
  { to: "/triggers", label: "Triggers", icon: <ScheduleIcon /> }
];

export default function Layout() {
  const [open, setOpen] = useState(true);
  const { user, logout } = useAuth();
  const { pathname } = useLocation();
  const today = new Date().toLocaleDateString("en-GB", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });

  return (
    <Box sx={{ display: "flex" }}>
      <AppBar position="fixed" sx={{ zIndex: (t) => t.zIndex.drawer + 1 }}>
        <Toolbar sx={{ minHeight: HEADER, gap: 2 }}>
          <Tooltip title={open ? "Hide menu" : "Show menu"}>
            <IconButton
              color="inherit"
              edge="start"
              onClick={() => setOpen(!open)}
            >
              <MenuIcon />
            </IconButton>
          </Tooltip>
          <Logo />
          <Box sx={{ flexGrow: 1 }}>
            <Typography variant="h5" sx={{ letterSpacing: 1, lineHeight: 1.1 }}>
              VAAHINI
            </Typography>
            <Typography color="text.secondary">
              Procurement &amp; Inventory Automation
            </Typography>
          </Box>
          <Typography
            color="text.secondary"
            sx={{ display: { xs: "none", md: "block" } }}
          >
            {today}
          </Typography>
          <Box
            sx={{
              textAlign: "right",
              mx: 1,
              display: { xs: "none", sm: "block" },
            }}
          >
            <Typography fontWeight={700} lineHeight={1.1}>
              {user?.full_name}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Super Admin
            </Typography>
          </Box>
          <NotificationBell />
          <ApprovalCenter />
          <Button
            variant="outlined"
            color="success"
            onClick={logout}
            sx={{ px: 3, borderWidth: 2 }}
          >
            Logout
          </Button>
        </Toolbar>
      </AppBar>

      <Drawer
        variant="persistent"
        open={open}
        sx={{
          width: open ? WIDTH : 0,
          flexShrink: 0,
          transition: "width .2s",
          "& .MuiDrawer-paper": { width: WIDTH, boxSizing: "border-box" },
        }}
      >
        <Toolbar sx={{ minHeight: HEADER }} />
        <List sx={{ pt: 2 }}>
          {MENU.map((m) => (
            <ListItemButton
              key={m.to}
              component={NavLink}
              to={m.to}
              selected={pathname.startsWith(m.to)}
            >
              <ListItemIcon>{m.icon}</ListItemIcon>
              <ListItemText
                primary={m.label}
                primaryTypographyProps={{
                  fontWeight: 600,
                  fontSize: "1.05rem",
                }}
              />
            </ListItemButton>
          ))}
        </List>
      </Drawer>

      <Box
        component="main"
        sx={{
          flexGrow: 1,
          p: 3,
          minWidth: 0,
          bgcolor: "background.default",
          minHeight: "100vh",
        }}
      >
        <Toolbar sx={{ minHeight: HEADER }} />
        <Outlet />
      </Box>
    </Box>
  );
}
