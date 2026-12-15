"""Creates a sample purchase request Excel for testing Use Case 1 (dates relative to today)."""
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

OUT = Path(__file__).parent / "input" / "purchase_requests.xlsx"


def due(days):
    return (date.today() + timedelta(days=days)).isoformat()


HEADERS = ["Request ID", "Department", "Requested By", "Product Code",
           "Product Name", "Quantity", "Preferred Supplier", "Required By", "Remarks"]

ROWS = [
    # --- valid requests ---
    ["PR-001", "Packing",     "Ravi Kumar", "P002", "Corrugated Carton Box 18x12x12", 500, "Mysore Packaging Co",     due(7),  ""],
    ["PR-002", "Admin",       "Anitha R",   "P001", "A4 Copier Paper (500 sheets)",   100, "",                        due(5),  "Urgent"],
    ["PR-003", "Maintenance", "Suresh B",   "P008", "Industrial Cable 2.5 sq mm 90m",  20, "Pune Electricals Pvt Ltd", due(12), ""],
    ["PR-004", "Safety",      "Meena S",    "P005", "Nitrile Safety Gloves (pair)",   200, "",                        due(6),  ""],
    # --- rows with problems the bot must catch ---
    ["PR-005", "Packing",     "Ravi Kumar", "P099", "Bubble Wrap Roll",                50, "",                        due(7),  "Product not in Odoo"],
    ["PR-006", "Admin",       "Anitha R",   "P003", "Packing Tape 2 inch",              0, "",                        due(5),  "Zero quantity"],
    ["PR-007", "Maintenance", "Suresh B",   "P006", "LED Tube Light 20W",              40, "Unknown Electricals Ltd", due(9),  "Supplier not in Odoo"],
    ["PR-008", "Packing",     "Ravi Kumar", "P002", "Corrugated Carton Box 18x12x12", 500, "Mysore Packaging Co",     due(7),  "Duplicate of PR-001"],
]

wb = Workbook()
ws = wb.active
ws.title = "Requests"
ws.append(HEADERS)
for cell in ws[1]:
    cell.font = Font(bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="1F4E78")
for row in ROWS:
    ws.append(row)
for col, width in zip("ABCDEFGHI", [11, 13, 14, 13, 32, 10, 28, 13, 22]):
    ws.column_dimensions[col].width = width

OUT.parent.mkdir(parents=True, exist_ok=True)
wb.save(OUT)
print(f"Created {OUT} with {len(ROWS)} requests (required-by dates from {due(5)} to {due(12)})")