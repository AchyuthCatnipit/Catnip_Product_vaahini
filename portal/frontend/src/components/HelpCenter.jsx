import { useEffect, useState } from "react";
import { useLocation } from "react-router-dom";
import {
  Box,
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  IconButton,
  ListItemIcon,
  Menu,
  MenuItem,
  MobileStepper,
  Stack,
  Tooltip,
  Typography,
} from "@mui/material";
import HelpOutlineIcon from "@mui/icons-material/HelpOutlineOutlined";
import MenuBookIcon from "@mui/icons-material/MenuBook";
import ExploreIcon from "@mui/icons-material/Explore";
import CloseIcon from "@mui/icons-material/Close";

const TOUR_KEY = "vaahini.tour.done";

// Most specific path first
const HELP = [
  [
    "/purchase/new-request",
    "New Purchase Request",
    "Ask for materials. The UC1 bot creates RFQs and emails the vendors.",
    [
      'Fill a form: choose the product, quantity and required-by date. Leave "Any vendor" to let the AI compare quotes.',
      "Upload Excel: download the template, fill it, upload. Each row is checked before anything is sent.",
      "Click Check first - red rows show exactly what is wrong. Only valid rows are submitted.",
      "Request History shows the RFQs each request created - click a chip to open it.",
    ],
  ],
  [
    "/purchase/vendor-ranking",
    "Vendor Ranking",
    "Vendors ranked by delivery, quality and price.",
    [
      "Score = Delivery 40% + Quality 30% + Price 30%. Parts without data are left out.",
      "Hover a score for its breakdown, hover Issues for Short / Excess / Wrong / Duplicate.",
      '"Needs attention" means a score below 60 - worth a conversation with that vendor.',
      "Click a vendor to open its full page.",
    ],
  ],
  [
    "/purchase/vendor/",
    "Vendor",
    "Everything about one vendor.",
    [
      "Tiles: spend, POs, on-time %, late deliveries and delivery issues.",
      "Prices: this vendor vs other vendors for the same products.",
      "Click an order to open the purchase order.",
    ],
  ],
  [
    "/purchase/order/",
    "Purchase Order",
    "One RFQ or purchase order with its lines and receipts.",
    [
      "Status shows where it is: RFQ, RFQ Sent, Purchase Order or Cancelled.",
      "Receipts list the deliveries made against this PO - click one to open it.",
      "Copy link shares this page with a colleague (they need to be logged in).",
    ],
  ],
  [
    "/purchase",
    "Purchase",
    "All RFQs and purchase orders, live from the ERP.",
    [
      "New purchase request starts UC1: RFQs -> vendor quotes -> AI comparison -> your approval.",
      "Search by PO number, vendor or product. Use the toolbar to filter, choose columns or export.",
      "Click any row to see the order; the arrow opens it as a full page.",
    ],
  ],
  [
    "/inventory/product/",
    "Product",
    "Stock and buying history for one product.",
    [
      "Tiles: on hand, incoming, forecast and min / max. LOW means below minimum.",
      "The chart shows stock day by day with the min and max lines.",
      "Vendors shows who supplies it, their price and lead time - Cheapest and Fastest are tagged.",
    ],
  ],
  [
    "/inventory/receipt/",
    "Goods Receipt",
    "One delivery (receipt) and what was received.",
    [
      "Received shows a number only once the receipt is Done.",
      "Open the challan attachment to compare with what arrived.",
    ],
  ],
  [
    "/inventory",
    "Inventory",
    "Stock levels, receipts, late deliveries and challan exceptions.",
    [
      "Upload challan: for paper or walk-in deliveries, upload a PDF or photo - the AI reads and checks it.",
      "Click a product in Stock Levels to see its history and vendors.",
      "Challan Exceptions lists SHORT / EXCESS / WRONG / DUPLICATE deliveries found by the AI.",
    ],
  ],
  [
    "/reports",
    "Reports",
    "AI savings, spend and supplier performance.",
    [
      "Choose a period at the top - every number follows it.",
      "AI savings compare the chosen quote with the other quotes for the same request.",
      "Excel and PDF report buttons download everything for your manager.",
    ],
  ],
  [
    "/approvals-history",
    "Approvals History",
    "Every approval, rejection and completed task.",
    [
      "Filter by type (PO approvals, goods receipts, tasks) and decision.",
      '"from ERP" marks older entries whose details were taken from the ERP.',
      "Export from the toolbar for audits.",
    ],
  ],
  [
    "/activity",
    "Activity",
    "What the bots did and the tasks waiting for people.",
    [
      "Tasks: mark escalations and follow-ups done, or open the approval waiting for you.",
      "The feed shows every bot action with time and reference.",
    ],
  ],
  [
    "/triggers",
    "Triggers",
    "When each bot runs by itself.",
    [
      "Run now starts a bot immediately and shows the result.",
      "Pause stops a schedule (for example during maintenance); Resume restarts it.",
      "A red Failed result shows the step that failed - check it before running again.",
    ],
  ],
  [
    "/users",
    "Users",
    "Create and manage portal users (Super Admin).",
    [
      "Passwords need 10+ characters with upper, lower, number and symbol.",
      "Disable a user instead of deleting - their history stays in the Audit Log.",
    ],
  ],
  [
    "/audit",
    "Audit Log",
    "Who did what and when.",
    ["Search or filter by category; export for compliance."],
  ],
  [
    "/profile",
    "My Profile",
    "Your name, phone, photo and email.",
    ["Changing your email needs your current password."],
  ],
  [
    "/dashboard",
    "Dashboard",
    "Today at a glance.",
    [
      "Use the period buttons to change the dates for all tiles and charts.",
      "Click a tile or row to go to the details.",
    ],
  ],
];

const TOUR = [
  [
    "Welcome to VAAHINI 👋",
    "VAAHINI automates purchasing and goods receipt. Bots and AI do the routine work; you make the decisions. This tour takes one minute.",
  ],
  [
    "The sidebar",
    "Operations: Dashboard, Purchase, Inventory, Activity, Reports and Approvals History. Automation: Triggers - when each bot runs. Admin: Users and Audit Log.",
  ],
  [
    "Approvals pop-up 📢",
    "When the AI has compared vendor quotes, or a delivery challan has been checked, a pop-up asks for your decision. The 📢 icon in the top bar opens it any time.",
  ],
  [
    "Notifications 🔔",
    "The bell lists everything the bots did: RFQs emailed, quotes read, POs confirmed, goods received, stock low.",
  ],
  [
    "Asking for materials",
    "Purchase -> New purchase request. Fill the form or upload an Excel - the bot creates and emails the RFQs, then brings the AI comparison back to you.",
  ],
  [
    "Deliveries without email",
    "Inventory -> Upload challan. Upload a PDF or a phone photo; the AI reads it, matches the PO and checks quantities before you confirm.",
  ],
  [
    "Need help?",
    "The ❓ button in the top bar explains the page you are on, and can replay this tour.",
  ],
];

function pageHelp(path) {
  return HELP.find(([p]) => path.startsWith(p)) || HELP[HELP.length - 1];
}

export default function HelpCenter() {
  const { pathname } = useLocation();
  const [anchor, setAnchor] = useState(null);
  const [helpOpen, setHelpOpen] = useState(false);
  const [tourOpen, setTourOpen] = useState(false);
  const [step, setStep] = useState(0);

  useEffect(() => {
    let done = false;
    try {
      done = localStorage.getItem(TOUR_KEY) === "1";
    } catch {
      /* storage blocked */
    }
    if (!done) {
      setStep(0);
      setTourOpen(true);
    }
  }, []);

  const finishTour = () => {
    try {
      localStorage.setItem(TOUR_KEY, "1");
    } catch {
      /* storage blocked */
    }
    setTourOpen(false);
  };

  const [, title, what, tips] = pageHelp(pathname);
  const [tTitle, tText] = TOUR[step];
  const last = step === TOUR.length - 1;

  return (
    <>
      <Tooltip title="Help">
        <IconButton color="inherit" onClick={(e) => setAnchor(e.currentTarget)}>
          <HelpOutlineIcon />
        </IconButton>
      </Tooltip>
      <Menu anchorEl={anchor} open={!!anchor} onClose={() => setAnchor(null)}>
        <MenuItem
          onClick={() => {
            setAnchor(null);
            setHelpOpen(true);
          }}
        >
          <ListItemIcon>
            <MenuBookIcon fontSize="small" />
          </ListItemIcon>
          Help for this page
        </MenuItem>
        <MenuItem
          onClick={() => {
            setAnchor(null);
            setStep(0);
            setTourOpen(true);
          }}
        >
          <ListItemIcon>
            <ExploreIcon fontSize="small" />
          </ListItemIcon>
          Take the tour again
        </MenuItem>
      </Menu>

      <Dialog
        open={helpOpen}
        onClose={() => setHelpOpen(false)}
        fullWidth
        maxWidth="sm"
      >
        <DialogTitle sx={{ display: "flex", alignItems: "center" }}>
          <Typography variant="h6" sx={{ flexGrow: 1, fontWeight: 700 }}>
            {title}
          </Typography>
          <IconButton onClick={() => setHelpOpen(false)}>
            <CloseIcon />
          </IconButton>
        </DialogTitle>
        <DialogContent dividers>
          <Typography sx={{ mb: 2 }}>{what}</Typography>
          <Stack spacing={1.25}>
            {tips.map((t) => (
              <Box key={t} sx={{ display: "flex", gap: 1.5 }}>
                <Typography sx={{ color: "primary.main", fontWeight: 800 }}>
                  •
                </Typography>
                <Typography>{t}</Typography>
              </Box>
            ))}
          </Stack>
        </DialogContent>
        <DialogActions>
          <Button
            onClick={() => {
              setHelpOpen(false);
              setStep(0);
              setTourOpen(true);
            }}
          >
            Take the tour
          </Button>
          <Button variant="contained" onClick={() => setHelpOpen(false)}>
            Got it
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog open={tourOpen} onClose={finishTour} fullWidth maxWidth="xs">
        <DialogTitle sx={{ fontWeight: 700 }}>{tTitle}</DialogTitle>
        <DialogContent>
          <Typography sx={{ minHeight: 96 }}>{tText}</Typography>
        </DialogContent>
        <MobileStepper
          variant="dots"
          steps={TOUR.length}
          position="static"
          activeStep={step}
          sx={{ bgcolor: "transparent", px: 3 }}
          backButton={
            <Button
              size="small"
              disabled={step === 0}
              onClick={() => setStep(step - 1)}
            >
              Back
            </Button>
          }
          nextButton={
            last ? (
              <Button size="small" variant="contained" onClick={finishTour}>
                Finish
              </Button>
            ) : (
              <Button
                size="small"
                variant="contained"
                onClick={() => setStep(step + 1)}
              >
                Next
              </Button>
            )
          }
        />
        <DialogActions>
          {!last && (
            <Button size="small" color="inherit" onClick={finishTour}>
              Skip tour
            </Button>
          )}
        </DialogActions>
      </Dialog>
    </>
  );
}
