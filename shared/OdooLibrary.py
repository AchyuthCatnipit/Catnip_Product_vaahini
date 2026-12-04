"""Robot Framework keywords for Odoo, built on the shared OdooClient."""
from shared.odoo_client import OdooClient


class OdooLibrary:
    ROBOT_LIBRARY_SCOPE = "GLOBAL"

    def __init__(self):
        self.odoo = None

    def connect_to_odoo(self):
        """Log in as the bot user from .env. Returns the user id."""
        self.odoo = OdooClient()
        return self.odoo.uid

    def get_purchase_orders(self, state=None):
        """All POs of the company, or only those in a state (draft / purchase)."""
        domain = [["state", "=", state]] if state else []
        return self.odoo.search_read("purchase.order", domain,
                                     ["name", "partner_id", "state", "amount_total"],
                                     order="name")

    def get_products_below_minimum(self):
        """Products whose stock on hand is below their reordering rule minimum."""
        rules = self.odoo.search_read("stock.warehouse.orderpoint", [],
                                      ["product_id", "product_min_qty", "qty_on_hand"])
        return [r for r in rules if r["qty_on_hand"] < r["product_min_qty"]]