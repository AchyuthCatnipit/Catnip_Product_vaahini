import { Component } from "react";
import { Box, Button, Collapse, Stack, Typography } from "@mui/material";
import ErrorOutlineIcon from "@mui/icons-material/Error";

// Catches a crash inside a page so the rest of the portal keeps working (no blank white screen)
export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { error: null, details: false };
  }

  static getDerivedStateFromError(error) {
    return { error };
  }

  componentDidCatch(error, info) {
    // Visible in F12 -> Console for troubleshooting
    console.error("VAAHINI page error:", error, info?.componentStack);
  }

  render() {
    const { error, details } = this.state;
    if (!error) return this.props.children;
    return (
      <Stack
        spacing={2}
        sx={{ alignItems: "center", textAlign: "center", mt: 8, px: 2 }}
      >
        <ErrorOutlineIcon sx={{ fontSize: 56, color: "error.main" }} />
        <Typography variant="h5" sx={{ fontWeight: 700 }}>
          Something went wrong on this page
        </Typography>
        <Typography color="text.secondary" sx={{ maxWidth: 520 }}>
          The rest of VAAHINI still works. Reload the page, or go back to your
          start page. If it happens again, send the details below to the support
          team.
        </Typography>
        <Stack direction="row" spacing={1}>
          <Button variant="contained" onClick={() => window.location.reload()}>
            Reload page
          </Button>
          <Button
            variant="outlined"
            onClick={() => {
              window.location.href = "/";
            }}
          >
            Go to my start page
          </Button>
        </Stack>
        <Button
          size="small"
          color="inherit"
          onClick={() => this.setState({ details: !details })}
        >
          {details ? "Hide details" : "Show details"}
        </Button>
        <Collapse in={details}>
          <Box
            component="pre"
            sx={{
              textAlign: "left",
              fontSize: 12,
              p: 2,
              maxWidth: 760,
              overflow: "auto",
              whiteSpace: "pre-wrap",
              border: 1,
              borderColor: "divider",
              borderRadius: 1,
              color: "error.light",
            }}
          >
            {String(error?.stack || error)}
          </Box>
        </Collapse>
      </Stack>
    );
  }
}
