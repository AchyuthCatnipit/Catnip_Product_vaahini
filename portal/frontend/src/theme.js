import { createTheme } from "@mui/material";
import { GridEmpty } from "./components/EmptyState";

// Sanmar colour scheme
export const SANMAR = {
  lime: "#A4FF1A",
  green: "#5FD34A",
  dark: "#1C1C1C",
  light: "#F1F1EE",
  grey: "#9B9B96",
  border: "rgba(95, 211, 74, 0.28)",
};

const theme = createTheme({
  palette: {
    mode: "dark",
    primary: { main: SANMAR.lime, contrastText: SANMAR.dark },
    success: { main: SANMAR.green, contrastText: SANMAR.dark },
    background: { default: SANMAR.dark, paper: SANMAR.dark },
    text: { primary: SANMAR.light, secondary: SANMAR.grey },
    divider: SANMAR.border,
  },
  typography: {
    fontFamily: '"Barlow Semi Condensed", "Segoe UI", sans-serif',
    h4: { fontWeight: 700 },
    h5: { fontWeight: 700 },
    h6: { fontWeight: 700 },
  },
  shape: { borderRadius: 12 },
  components: {
    MuiCssBaseline: {
      styleOverrides: {
        body: { backgroundColor: SANMAR.dark },
        "*": {
          scrollbarWidth: "thin",
          scrollbarColor: `${SANMAR.border} ${SANMAR.dark}`,
        },
        // Stop Chrome's blue autofill background - keep fields black
        "input:-webkit-autofill, input:-webkit-autofill:hover, input:-webkit-autofill:focus, input:-webkit-autofill:active":
          {
            WebkitBoxShadow: `0 0 0 1000px ${SANMAR.dark} inset !important`,
            WebkitTextFillColor: `${SANMAR.light} !important`,
            caretColor: SANMAR.light,
            transition: "background-color 99999s ease-in-out 0s",
          },
      },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: {
          backgroundColor: SANMAR.dark,
          "& .MuiOutlinedInput-notchedOutline": { borderColor: SANMAR.border },
          "&:hover .MuiOutlinedInput-notchedOutline": {
            borderColor: SANMAR.green,
          },
          "&.Mui-focused .MuiOutlinedInput-notchedOutline": {
            borderColor: SANMAR.lime,
            borderWidth: 2,
          },
        },
      },
    },
    MuiPaper: { styleOverrides: { root: { backgroundImage: "none" } } },
    MuiCard: {
      styleOverrides: {
        root: {
          border: `1px solid ${SANMAR.border}`,
          backgroundColor: SANMAR.dark,
        },
      },
    },
    MuiAppBar: {
      styleOverrides: {
        root: {
          backgroundColor: SANMAR.dark,
          boxShadow: "none",
          borderBottom: `1px solid ${SANMAR.border}`,
        },
      },
    },
    MuiDrawer: {
      styleOverrides: {
        paper: {
          backgroundColor: SANMAR.dark,
          borderRight: `1px solid ${SANMAR.border}`,
        },
      },
    },
    MuiListItemButton: {
      styleOverrides: {
        root: {
          margin: "4px 10px",
          borderRadius: 10,
          "& .MuiListItemIcon-root": { color: SANMAR.grey },
          "&:hover": { backgroundColor: "rgba(164,255,26,0.08)" },
          "&.Mui-selected, &.Mui-selected:hover": {
            backgroundColor: "rgba(164,255,26,0.14)",
            color: SANMAR.lime,
            "& .MuiListItemIcon-root": { color: SANMAR.lime },
          },
        },
      },
    },
    MuiDialog: {
      styleOverrides: {
        paper: {
          border: `1px solid ${SANMAR.green}`,
          backgroundColor: SANMAR.dark,
          backgroundImage: "none",
        },
      },
    },
    MuiDialogTitle: {
      defaultProps: { component: "div" },
    },
    MuiButton: {
      styleOverrides: {
        root: { textTransform: "none", fontWeight: 700, fontSize: "1rem" },
      },
    },
    MuiDataGrid: {
      defaultProps: {
        showToolbar: true,
        slots: { noRowsOverlay: GridEmpty, noResultsOverlay: GridEmpty },
        slotProps: {
          loadingOverlay: { variant: "skeleton", noRowsVariant: "skeleton" },
          baseSelect: { native: true },
          toolbar: {
            // Search box always open on every table (searches all columns)
            quickFilterProps: { defaultExpanded: true, debounceMs: 250 },
            csvOptions: {
              utf8WithBom: true,
              fileName: `VAAHINI-${new Date().toISOString().slice(0, 10)}`,
            },
            printOptions: { hideFooter: true, hideToolbar: true },
          },
        },
      },
      styleOverrides: {
        root: {
          border: `1px solid ${SANMAR.border}`,
          backgroundColor: SANMAR.dark,
        },
        columnHeaders: { backgroundColor: "#232323" },
      },
    },
  },
});

export default theme;
