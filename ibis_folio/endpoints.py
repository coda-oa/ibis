from dataclasses import dataclass


@dataclass(frozen=True)
class Collection:
    name: str
    path: str
    key: str
    query: str | None = None


COLLECTIONS = (
    Collection("order_lines", "/orders/order-lines", "poLines"),
    Collection("composite_orders", "/orders/composite-orders", "purchaseOrders"),
    Collection("organizations", "/organizations/organizations", "organizations"),
    Collection("invoices", "/invoice/invoices", "invoices"),
    Collection(
        "invoice_lines",
        "/invoice/invoice-lines",
        "invoiceLines",
        "cql.allRecords=1",
    ),
    Collection(
        "encumbrances",
        "/finance/transactions",
        "transactions",
        'transactionType=="Encumbrance"',
    ),
    Collection("instances", "/inventory/instances", "instances"),
    Collection(
        "acquisition_methods",
        "/orders/acquisition-methods",
        "acquisitionMethods",
    ),
    Collection("material_types", "/material-types", "mtypes"),
    Collection("instance_types", "/instance-types", "instanceTypes"),
    Collection("identifier_types", "/identifier-types", "identifierTypes"),
    Collection("modes_of_issuance", "/modes-of-issuance", "issuanceModes"),
    Collection("statistical_codes", "/statistical-codes", "statisticalCodes"),
    Collection(
        "acquisition_units",
        "/acquisitions-units/units",
        "acquisitionsUnits",
    ),
    Collection("fiscal_years", "/finance/fiscal-years", "fiscalYears"),
)
