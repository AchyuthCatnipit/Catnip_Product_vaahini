import { useNavigate, useParams } from "react-router-dom";
import { Alert, Box, Card, CircularProgress, Stack } from "@mui/material";
import PageHeader from "../components/PageHeader";
import DetailActions from "../components/DetailActions";
import { OrderView, useOrder } from "../components/OrderDialog";
import { PoStatus, ReceiptStatus } from "../components/Chips";

export default function PurchaseOrderPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { o, error, reload } = useOrder(Number(id));

  return (
    <Stack spacing={2}>
      <PageHeader
        title={o ? o.reference : "Purchase Order"}
        subtitle={
          o ? [o.vendor, o.source].filter(Boolean).join(" · ") : "Loading..."
        }
        onRefresh={reload}
        actions={<DetailActions backTo="/purchase?tab=all" />}
      />
      {o && (
        <Stack direction="row" spacing={1}>
          <PoStatus state={o.state} />
          <ReceiptStatus value={o.receipt_status} />
        </Stack>
      )}
      {error && <Alert severity="error">{error}</Alert>}
      {!o && !error && (
        <Box sx={{ display: "flex", justifyContent: "center", py: 8 }}>
          <CircularProgress />
        </Box>
      )}
      {o && (
        <Card sx={{ p: { xs: 2, md: 3 } }}>
          <OrderView
            o={o}
            onOpenReceipt={(rid) => navigate(`/inventory/receipt/${rid}`)}
          />
        </Card>
      )}
    </Stack>
  );
}
