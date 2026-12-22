import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  AppBar,
  Avatar,
  Box,
  ButtonBase,
  Chip,
  Divider,
  Drawer,
  IconButton,
  List,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  ListSubheader,
  Menu,
  MenuItem,
  Toolbar,
  Tooltip,
  Typography,
  useMediaQuery,
} from "@mui/material";
import { useTheme } from "@mui/material/styles";
import MenuIcon from "@mui/icons-material/Menu";
import MenuOpenIcon from "@mui/icons-material/MenuOpen";
import DashboardIcon from "@mui/icons-material/Dashboard";
import ShoppingCartIcon from "@mui/icons-material/ShoppingCart";
import InventoryIcon from "@mui/icons-material/Inventory2";
import TimelineIcon from "@mui/icons-material/Timeline";
import ScheduleIcon from "@mui/icons-material/Schedule";
import PeopleIcon from "@mui/icons-material/People";
import HistoryIcon from "@mui/icons-material/History";
import PersonIcon from "@mui/icons-material/Person";
import LockResetIcon from "@mui/icons-material/LockReset";
import LogoutIcon from "@mui/icons-material/Logout";
import KeyboardArrowDownIcon from "@mui/icons-material/KeyboardArrowDown";
import { useAuth } from "../auth/AuthContext";
import { SANMAR } from "../theme";
import api from "../api";
import Logo from "./Logo";
import ApprovalCenter from "./ApprovalCenter";
import NotificationBell from "./NotificationBell";
import AssessmentIcon from '@mui/icons-material/Assessment'
import TaskAltIcon from '@mui/icons-material/TaskAlt'

const FULL = 240;
const MINI = 72;
const HEADER = 88;

// roles: which roles see the item (empty = everyone). Super Admin always sees everything.
const SECTIONS = [
  {
    title: "Operations",
    items: [
      { to: "/dashboard", label: "Dashboard", icon: <DashboardIcon /> },
      { to: "/purchase", label: "Purchase", icon: <ShoppingCartIcon /> },
      { to: "/inventory", label: "Inventory", icon: <InventoryIcon /> },
      { to: "/activity", label: "Activity", icon: <TimelineIcon /> },
      { to: "/reports", label: "Reports", icon: <AssessmentIcon /> },
      { to: "/approvals-history", label: "Approvals History", icon: <TaskAltIcon /> }
    ],
  },
  {
    title: "Automation",
    items: [
      {
        to: "/triggers",
        label: "Triggers",
        icon: <ScheduleIcon />,
        roles: ["super_admin"],
      },
    ],
  },
  {
    title: "Admin",
    items: [
      {
        to: "/users",
        label: "Users",
        icon: <PeopleIcon />,
        roles: ["super_admin"],
      },
      {
        to: "/audit",
        label: "Audit Log",
        icon: <HistoryIcon />,
        roles: ["super_admin"],
      },
    ],
  },
];

const ROLE_LABELS = {
  super_admin: "Super Admin",
  procurement_manager: "Procurement Manager",
  purchase_executive: "Purchase Executive",
  warehouse_supervisor: "Warehouse Supervisor",
  viewer: "Viewer",
};

const initials = (name = "") =>
  name
    .split(/\s+|_/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join("") || "?";

const canSee = (item, role) =>
  !item.roles || role === "super_admin" || item.roles.includes(role);

function readCompact() {
  try {
    return localStorage.getItem("vaahini.sidebar") === "compact";
  } catch {
    return false;
  }
}

function saveCompact(value) {
  try {
    localStorage.setItem("vaahini.sidebar", value ? "compact" : "full");
  } catch {
    /* storage not available - ignore */
  }
}

function UserMenu({ user, onLogout }) {
  const navigate = useNavigate();
  const [anchor, setAnchor] = useState(null);
  const [me, setMe] = useState(null);

  useEffect(() => {
    const load = () =>
      api
        .get("/profile")
        .then((r) => setMe(r.data))
        .catch(() => {});
    load();
    window.addEventListener("vaahini:profile-updated", load);
    return () => window.removeEventListener("vaahini:profile-updated", load);
  }, []);

  const u = me || user || {};
  const role = u.role_label || ROLE_LABELS[u.role] || "Super Admin";
  const go = (path) => {
    setAnchor(null);
    navigate(path);
  };
  const avatar = (size) => (
    <Avatar
      src={u.avatar_url || undefined}
      sx={{
        width: size,
        height: size,
        bgcolor: SANMAR.lime,
        color: "#111",
        fontWeight: 800,
        fontSize: size / 2.6,
      }}
    >
      {initials(u.full_name)}
    </Avatar>
  );

  return (
    <>
      <Tooltip title="Account">
        <ButtonBase
          onClick={(e) => setAnchor(e.currentTarget)}
          sx={{
            borderRadius: 8,
            px: { xs: 0.5, sm: 1 },
            py: 0.5,
            gap: 1.2,
            border: `1px solid ${SANMAR.border}`,
          }}
        >
          {avatar(42)}
          <Box sx={{ textAlign: "left", display: { xs: "none", lg: "block" } }}>
            <Typography sx={{ fontWeight: 700, lineHeight: 1.1 }}>
              {u.full_name}
            </Typography>
            <Typography variant="body2" color="text.secondary">
              {role}
            </Typography>
          </Box>
          <KeyboardArrowDownIcon
            sx={{
              color: "text.secondary",
              display: { xs: "none", sm: "block" },
            }}
          />
        </ButtonBase>
      </Tooltip>

      <Menu
        anchorEl={anchor}
        open={!!anchor}
        onClose={() => setAnchor(null)}
        anchorOrigin={{ vertical: "bottom", horizontal: "right" }}
        transformOrigin={{ vertical: "top", horizontal: "right" }}
        slotProps={{
          paper: {
            sx: {
              mt: 1,
              minWidth: 280,
              border: `1px solid ${SANMAR.border}`,
              bgcolor: "background.default",
            },
          },
        }}
      >
        <Box
          sx={{
            px: 2,
            py: 1.5,
            display: "flex",
            alignItems: "center",
            gap: 1.5,
          }}
        >
          {avatar(52)}
          <Box sx={{ minWidth: 0 }}>
            <Typography fontWeight={700} noWrap>
              {u.full_name}
            </Typography>
            <Typography variant="body2" color="text.secondary" noWrap>
              {u.email}
            </Typography>
            <Chip
              size="small"
              color="primary"
              variant="outlined"
              label={role}
              sx={{ mt: 0.5 }}
            />
          </Box>
        </Box>
        <Divider />
        <MenuItem onClick={() => go("/profile")} sx={{ py: 1.2 }}>
          <ListItemIcon>
            <PersonIcon fontSize="small" />
          </ListItemIcon>
          My Profile
        </MenuItem>
        <MenuItem onClick={() => go("/change-password")} sx={{ py: 1.2 }}>
          <ListItemIcon>
            <LockResetIcon fontSize="small" />
          </ListItemIcon>
          Change Password
        </MenuItem>
        <Divider />
        <MenuItem
          onClick={() => {
            setAnchor(null);
            onLogout();
          }}
          sx={{ py: 1.2, color: "error.main" }}
        >
          <ListItemIcon>
            <LogoutIcon fontSize="small" sx={{ color: "error.main" }} />
          </ListItemIcon>
          Logout
        </MenuItem>
      </Menu>
    </>
  );
}

function SideMenu({ compact, role, onNavigate }) {
  const { pathname } = useLocation();
  return (
    <Box
      sx={{
        display: "flex",
        flexDirection: "column",
        height: `calc(100vh - ${HEADER}px)`,
      }}
    >
      <Box
        sx={{
          flexGrow: 1,
          overflowY: "auto",
          overflowX: "hidden",
          pt: 1,
          scrollbarWidth: "thin",
          scrollbarColor: `${SANMAR.border} transparent`,
        }}
      >
        {SECTIONS.map((section, i) => {
          const items = section.items.filter((it) => canSee(it, role));
          if (!items.length) return null;
          return (
            <List
              key={section.title}
              disablePadding
              subheader={
                compact ? (
                  i > 0 ? (
                    <Divider sx={{ my: 1, mx: 1.5 }} />
                  ) : null
                ) : (
                  <ListSubheader
                    disableSticky
                    sx={{
                      bgcolor: "transparent",
                      color: "text.secondary",
                      fontSize: "0.75rem",
                      fontWeight: 800,
                      letterSpacing: 1.5,
                      lineHeight: "32px",
                      mt: i > 0 ? 0.5 : 0,
                    }}
                  >
                    {section.title.toUpperCase()}
                  </ListSubheader>
                )
              }
            >
              {items.map((m) => {
                const button = (
                  <ListItemButton
                    key={m.to}
                    component={NavLink}
                    to={m.to}
                    onClick={onNavigate}
                    selected={pathname.startsWith(m.to)}
                    sx={{
                      mx: 1,
                      my: 0.25,
                      py: 0.75,
                      borderRadius: 2,
                      minHeight: 44,
                      justifyContent: compact ? "center" : "flex-start",
                      px: compact ? 0 : 2,
                    }}
                  >
                    <ListItemIcon
                      sx={{
                        minWidth: compact ? 0 : 44,
                        justifyContent: "center",
                      }}
                    >
                      {m.icon}
                    </ListItemIcon>
                    {!compact && (
                      <ListItemText
                        primary={m.label}
                        slotProps={{
                          primary: {
                            sx: { fontWeight: 600, fontSize: "1.05rem" },
                          },
                        }}
                      />
                    )}
                  </ListItemButton>
                );
                return compact ? (
                  <Tooltip key={m.to} title={m.label} placement="right" arrow>
                    {button}
                  </Tooltip>
                ) : (
                  button
                );
              })}
            </List>
          );
        })}
      </Box>
      {!compact && (
        <Typography
          variant="caption"
          color="text.secondary"
          sx={{ p: 2, borderTop: `1px solid ${SANMAR.border}` }}
        >
          VAAHINI v1.0 · Procurement &amp; Inventory
        </Typography>
      )}
    </Box>
  );
}

export default function Layout() {
  const theme = useTheme();
  const small = useMediaQuery(theme.breakpoints.down("md")); // below ~900px: slide-in menu
  const [compact, setCompact] = useState(readCompact);
  const [mobileOpen, setMobileOpen] = useState(false);
  const { user, logout } = useAuth();
  const role = user?.role || "super_admin";
  const width = compact ? MINI : FULL;
  const today = new Date().toLocaleDateString("en-GB", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });

  const toggle = () => {
    if (small) {
      setMobileOpen(true);
      return;
    }
    setCompact(!compact);
    saveCompact(!compact);
  };

  return (
    <Box sx={{ display: "flex" }}>
      <AppBar position="fixed" sx={{ zIndex: (t) => t.zIndex.drawer + 1 }}>
        <Toolbar
          sx={{
            minHeight: HEADER,
            gap: { xs: 1, sm: 2 },
            px: { xs: 1, sm: 2 },
          }}
        >
          <Tooltip
            title={
              small ? "Open menu" : compact ? "Expand menu" : "Collapse menu"
            }
          >
            <IconButton color="inherit" edge="start" onClick={toggle}>
              {small || compact ? <MenuIcon /> : <MenuOpenIcon />}
            </IconButton>
          </Tooltip>
          <Box sx={{ display: { xs: "none", sm: "block" } }}>
            <Logo />
          </Box>
          <Box sx={{ flexGrow: 1, minWidth: 0 }}>
            <Typography
              variant="h5"
              noWrap
              sx={{
                letterSpacing: 1,
                lineHeight: 1.1,
                fontSize: { xs: "1.25rem", sm: "1.5rem" },
              }}
            >
              VAAHINI
            </Typography>
            <Typography
              color="text.secondary"
              noWrap
              sx={{ display: { xs: "none", md: "block" } }}
            >
              Procurement &amp; Inventory Automation
            </Typography>
          </Box>
          <Typography
            color="text.secondary"
            sx={{ display: { xs: "none", lg: "block" } }}
          >
            {today}
          </Typography>
          <NotificationBell />
          <ApprovalCenter />
          <UserMenu user={user} onLogout={logout} />
        </Toolbar>
      </AppBar>

      {small ? (
        <Drawer
          variant="temporary"
          open={mobileOpen}
          onClose={() => setMobileOpen(false)}
          ModalProps={{ keepMounted: true }}
          sx={{
            "& .MuiDrawer-paper": { width: FULL, boxSizing: "border-box" },
          }}
        >
          <Toolbar sx={{ minHeight: HEADER }} />
          <SideMenu
            compact={false}
            role={role}
            onNavigate={() => setMobileOpen(false)}
          />
        </Drawer>
      ) : (
        <Drawer
          variant="permanent"
          sx={{
            width,
            flexShrink: 0,
            transition: "width .2s",
            "& .MuiDrawer-paper": {
              width,
              boxSizing: "border-box",
              overflowX: "hidden",
              transition: "width .2s",
            },
          }}
        >
          <Toolbar sx={{ minHeight: HEADER }} />
          <SideMenu compact={compact} role={role} />
        </Drawer>
      )}

      <Box
        component="main"
        sx={{
          flexGrow: 1,
          p: { xs: 1.5, sm: 2, md: 3 },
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
