import { useCallback, useEffect, useRef, useState } from "react";
import {
  Button,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  LinearProgress,
  Typography,
} from "@mui/material";
import { useAuth } from "../auth/AuthContext";

const IDLE_MS = 30 * 60 * 1000; // log out after 30 minutes without activity
const WARN_MS = 60 * 1000; // warn 1 minute before
const KEY = "vaahini.lastActivity";
const EVENTS = [
  "mousemove",
  "mousedown",
  "keydown",
  "scroll",
  "touchstart",
  "wheel",
];

const read = () => {
  try {
    return Number(localStorage.getItem(KEY)) || Date.now();
  } catch {
    return Date.now();
  }
};
const write = (t) => {
  try {
    localStorage.setItem(KEY, String(t));
  } catch {
    /* storage blocked */
  }
};

export default function IdleTimer() {
  const { logout } = useAuth();
  const [left, setLeft] = useState(null); // ms left while the warning is shown
  const lastWrite = useRef(0);

  const touch = useCallback(() => {
    const now = Date.now();
    if (now - lastWrite.current > 5000) {
      lastWrite.current = now;
      write(now);
    } // shared across tabs
  }, []);

  useEffect(() => {
    write(Date.now());
    EVENTS.forEach((e) => window.addEventListener(e, touch, { passive: true }));
    const t = setInterval(() => {
      const idle = Date.now() - read();
      if (idle >= IDLE_MS) {
        try {
          sessionStorage.setItem(
            "vaahini.logoutReason",
            "You were signed out after 30 minutes without activity.",
          );
        } catch {
          /* ignore */
        }
        logout();
      } else if (idle >= IDLE_MS - WARN_MS) {
        setLeft(IDLE_MS - idle);
      } else {
        setLeft(null);
      }
    }, 1000);
    return () => {
      EVENTS.forEach((e) => window.removeEventListener(e, touch));
      clearInterval(t);
    };
  }, [logout, touch]);

  const stay = () => {
    write(Date.now());
    setLeft(null);
  };

  return (
    <Dialog open={left != null} onClose={stay} maxWidth="xs" fullWidth>
      <DialogTitle sx={{ fontWeight: 700 }}>Still there?</DialogTitle>
      <DialogContent>
        <Typography sx={{ mb: 2 }}>
          For security you will be signed out in{" "}
          <b>{Math.ceil((left || 0) / 1000)} seconds</b> because there has been
          no activity.
        </Typography>
        <LinearProgress
          variant="determinate"
          value={((left || 0) / WARN_MS) * 100}
        />
      </DialogContent>
      <DialogActions>
        <Button color="inherit" onClick={() => logout()}>
          Sign out now
        </Button>
        <Button variant="contained" onClick={stay}>
          Stay signed in
        </Button>
      </DialogActions>
    </Dialog>
  );
}
