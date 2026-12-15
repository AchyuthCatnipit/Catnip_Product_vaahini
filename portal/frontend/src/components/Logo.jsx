import { Box } from "@mui/material";
import WarehouseIcon from "@mui/icons-material/Warehouse";

export default function Logo({ size = 52 }) {
  return (
    <Box
      sx={{
        width: size,
        height: size,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <Box
        sx={{
          width: size * 0.72,
          height: size * 0.72,
          bgcolor: "primary.main",
          borderRadius: 2,
          transform: "rotate(45deg)",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
        }}
      >
        <WarehouseIcon
          sx={{
            transform: "rotate(-45deg)",
            color: "primary.contrastText",
            fontSize: size * 0.42,
          }}
        />
      </Box>
    </Box>
  );
}
