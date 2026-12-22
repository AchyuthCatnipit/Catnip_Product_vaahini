import { useParams } from "react-router-dom";
import { Alert, Box, Card, CircularProgress, Stack } from "@mui/material";
import PageHeader from "../components/PageHeader";
import DetailActions from "../components/DetailActions";
import { ReceiptView, useReceipt } from "../components/ReceiptDialog";
import { PickStatus } from "../components/Chips";

export default function ReceiptPage() {
  const { id } = useParams();
  const { r, error, reload } = useReceipt(Number(id));

  return (
    <Stack spacing={2}>
      <PageHeader
        title={r ? r.reference : "Receipt"}
        subtitle={
          r
            ? [r.vendor, r.po && `PO ${r.po}`].filter(Boolean).join(" · ")
            : "Loading..."
        }
        onRefresh={reload}
        actions={<DetailActions backTo="/inventory?tab=receipts" />}
      />
      {r && (
        <Box>
          <PickStatus value={r.status} />
        </Box>
      )}
      {error && <Alert severity="error">{error}</Alert>}
      {!r && !error && (
        <Box sx={{ display: "flex", justifyContent: "center", py: 8 }}>
          <CircularProgress />
        </Box>
      )}
      {r && (
        <Card sx={{ p: { xs: 2, md: 3 } }}>
          <ReceiptView r={r} />
        </Card>
      )}
    </Stack>
  );
}
