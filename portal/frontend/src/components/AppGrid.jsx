import { useMemo } from "react";
import { DataGrid } from "@mui/x-data-grid";
import { withExport } from "../utils/exportLabels";

// The normal DataGrid + friendly labels in CSV export and print.
export default function AppGrid({ columns, ...props }) {
  const cols = useMemo(() => withExport(columns), [columns]);
  return <DataGrid {...props} columns={cols} />;
}
