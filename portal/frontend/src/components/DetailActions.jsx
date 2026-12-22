import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Button } from "@mui/material";
import ArrowBackIcon from "@mui/icons-material/ArrowBack";
import LinkIcon from "@mui/icons-material/Link";
import CheckIcon from "@mui/icons-material/Check";

export default function DetailActions({ backTo }) {
  const navigate = useNavigate();
  const [copied, setCopied] = useState(false);

  const back = () => {
    if ((window.history.state?.idx ?? 0) > 0) navigate(-1);
    else navigate(backTo);
  };
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      /* clipboard blocked - ignore */
    }
  };

  return (
    <>
      <Button startIcon={<ArrowBackIcon />} onClick={back}>
        Back
      </Button>
      <Button
        variant="outlined"
        startIcon={copied ? <CheckIcon /> : <LinkIcon />}
        onClick={copy}
      >
        {copied ? "Link copied" : "Copy link"}
      </Button>
    </>
  );
}
