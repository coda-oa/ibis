from dataclasses import dataclass

from scripts.seed_folio_baseline import (
    ACQUISITION_METHOD_VALUE,
    FISCAL_YEAR_CODE,
    FUND_CODE,
    ISBN_NAME,
    LOCATION_CODE,
    MATERIAL_TYPE_NAME,
)

from tests.integration.folio_api import FolioApi, JsonObject, find_record, unique


@dataclass(frozen=True)
class BaselineRefs:
    material_type: JsonObject
    isbn_type: JsonObject
    acquisition_method: JsonObject
    fund: JsonObject
    location: JsonObject
    fiscal_year: JsonObject


@dataclass(frozen=True)
class PaidPublicationFixture:
    vendor_id: str
    material_type_name: str
    product_id: str
    order_id: str
    line_id: str
    invoice_id: str


def _record_id(record: JsonObject) -> str:
    value = record.get("id")
    if not isinstance(value, str):
        raise ValueError("FOLIO record has no string id")
    return value


def baseline_refs(api: FolioApi) -> BaselineRefs:
    return BaselineRefs(
        material_type=find_record(
            api.get("/material-types", limit=1000),
            "mtypes",
            "name",
            MATERIAL_TYPE_NAME,
        ),
        isbn_type=find_record(
            api.get("/identifier-types", limit=1000),
            "identifierTypes",
            "name",
            ISBN_NAME,
        ),
        acquisition_method=find_record(
            api.get("/orders/acquisition-methods", limit=1000),
            "acquisitionMethods",
            "value",
            ACQUISITION_METHOD_VALUE,
        ),
        fund=find_record(
            api.get("/finance/funds", limit=1000),
            "funds",
            "code",
            FUND_CODE,
        ),
        location=find_record(
            api.get("/locations", limit=1000),
            "locations",
            "code",
            LOCATION_CODE,
        ),
        fiscal_year=find_record(
            api.get("/finance/fiscal-years", limit=1000),
            "fiscalYears",
            "code",
            FISCAL_YEAR_CODE,
        ),
    )


def create_vendor(api: FolioApi) -> JsonObject:
    return api.post(
        "/organizations/organizations",
        {
            "name": unique("Vendor"),
            "code": unique("V"),
            "isVendor": True,
            "status": "Active",
        },
    )


def create_one_time_order(
    api: FolioApi,
    refs: BaselineRefs,
    vendor_id: str,
    *,
    product_id: str,
    price: float = 10.0,
    currency: str = "USD",
) -> JsonObject:
    return api.post(
        "/orders/composite-orders",
        {
            "poNumber": unique("PO").replace("-", "")[:22],
            "vendor": vendor_id,
            "orderType": "One-Time",
            "approved": True,
            "workflowStatus": "Open",
            "poLines": [
                {
                    "titleOrPackage": unique("Book"),
                    "orderFormat": "Physical Resource",
                    "acquisitionMethod": _record_id(refs.acquisition_method),
                    "isPackage": False,
                    "source": "User",
                    "details": {
                        "productIds": [
                            {
                                "productId": product_id,
                                "productIdType": _record_id(refs.isbn_type),
                            }
                        ]
                    },
                    "cost": {
                        "currency": currency,
                        "listUnitPrice": price,
                        "quantityPhysical": 1,
                        "quantityElectronic": 0,
                        "poLineEstimatedPrice": price,
                    },
                    "physical": {
                        "materialType": _record_id(refs.material_type),
                        "createInventory": "Instance, Holding, Item",
                    },
                    "locations": [
                        {
                            "locationId": _record_id(refs.location),
                            "quantity": 1,
                            "quantityPhysical": 1,
                            "quantityElectronic": 0,
                        }
                    ],
                    "fundDistribution": [
                        {
                            "fundId": _record_id(refs.fund),
                            "code": refs.fund["code"],
                            "distributionType": "percentage",
                            "value": 100.0,
                        }
                    ],
                }
            ],
        },
    )


def create_ongoing_order(
    api: FolioApi,
    refs: BaselineRefs,
    vendor_id: str,
    *,
    title: str,
    tags: tuple[str, ...] = (),
    price: float = 1500.0,
    currency: str = "USD",
) -> JsonObject:
    return api.post(
        "/orders/composite-orders",
        {
            "poNumber": unique("PO").replace("-", "")[:22],
            "vendor": vendor_id,
            "orderType": "Ongoing",
            "ongoing": {
                "interval": 12,
                "isSubscription": True,
                "manualRenewal": False,
            },
            "approved": True,
            "workflowStatus": "Open",
            "poLines": [
                {
                    "titleOrPackage": title,
                    "orderFormat": "Physical Resource",
                    "acquisitionMethod": _record_id(refs.acquisition_method),
                    "isPackage": False,
                    "source": "User",
                    "details": {"productIds": []},
                    "cost": {
                        "currency": currency,
                        "listUnitPrice": price,
                        "quantityPhysical": 1,
                        "quantityElectronic": 0,
                        "poLineEstimatedPrice": price,
                    },
                    "physical": {
                        "materialType": _record_id(refs.material_type),
                        "createInventory": "Instance, Holding, Item",
                    },
                    "locations": [
                        {
                            "locationId": _record_id(refs.location),
                            "quantity": 1,
                            "quantityPhysical": 1,
                            "quantityElectronic": 0,
                        }
                    ],
                    "fundDistribution": [
                        {
                            "fundId": _record_id(refs.fund),
                            "code": refs.fund["code"],
                            "distributionType": "percentage",
                            "value": 100.0,
                        }
                    ],
                    "tags": {"tagList": list(tags)},
                }
            ],
        },
    )


def create_invoice(
    api: FolioApi,
    vendor_id: str,
    fiscal_year_id: str,
    *,
    currency: str = "USD",
    adjustments: tuple[JsonObject, ...] = (),
) -> JsonObject:
    payload: JsonObject = {
        "folioInvoiceNo": unique("INV"),
        "vendorInvoiceNo": unique("VENDORINV"),
        "vendorId": vendor_id,
        "currency": currency,
        "invoiceDate": "2026-11-24T00:00:00.000+00:00",
        "status": "Open",
        "paymentMethod": "Check",
        "source": "User",
        "fiscalYearId": fiscal_year_id,
    }
    if adjustments:
        payload["adjustments"] = list(adjustments)
    return api.post("/invoice/invoices", payload)


def create_invoice_line(
    api: FolioApi,
    invoice_id: str,
    po_line_id: str,
    fund: JsonObject,
    *,
    amount: float = 10.0,
    release_encumbrance: bool = True,
) -> JsonObject:
    return api.post(
        "/invoice/invoice-lines",
        {
            "invoiceId": invoice_id,
            "poLineId": po_line_id,
            "description": unique("Book line"),
            "quantity": 1,
            "invoiceLineStatus": "Open",
            "releaseEncumbrance": release_encumbrance,
            "fundDistributions": [
                {
                    "fundId": _record_id(fund),
                    "code": fund["code"],
                    "distributionType": "percentage",
                    "value": 100.0,
                }
            ],
            "total": amount,
            "subTotal": amount,
        },
    )


def create_adjustment_preset(api: FolioApi) -> JsonObject:
    return api.post(
        "/invoice-storage/adjustment-presets",
        {
            "description": unique("VAT"),
            "exportToAccounting": False,
            "prorate": "Not prorated",
            "relationToTotal": "In addition to",
            "type": "Amount",
            "alwaysShow": False,
            "defaultAmount": 190.0,
        },
    )


def create_invoice_adjustment(
    preset: JsonObject,
    fund: JsonObject,
    *,
    amount: float = 190.0,
) -> JsonObject:
    return {
        "adjustmentId": _record_id(preset),
        "description": str(preset.get("description")),
        "exportToAccounting": False,
        "type": "Amount",
        "value": amount,
        "prorate": "Not prorated",
        "relationToTotal": "In addition to",
        "fundDistributions": [
            {
                "fundId": _record_id(fund),
                "code": fund["code"],
                "distributionType": "percentage",
                "value": 100.0,
            }
        ],
    }


def approve_and_pay_invoice(api: FolioApi, invoice_id: str) -> None:
    current = api.get(f"/invoice/invoices/{invoice_id}")
    current["status"] = "Approved"
    api.put(f"/invoice/invoices/{invoice_id}", current)
    current = api.get(f"/invoice/invoices/{invoice_id}")
    current["status"] = "Paid"
    api.put(f"/invoice/invoices/{invoice_id}", current)


def create_paid_publication(api: FolioApi) -> PaidPublicationFixture:
    refs = baseline_refs(api)
    vendor = create_vendor(api)
    product_id = unique("978-3-11")
    order = create_one_time_order(
        api,
        refs,
        _record_id(vendor),
        product_id=product_id,
    )
    lines = order.get("poLines")
    if not isinstance(lines, list) or not lines:
        raise AssertionError("created order has no PO lines")
    line = lines[0]
    if not isinstance(line, dict):
        raise AssertionError("created PO line is not an object")
    line_id = _record_id(line)
    invoice = create_invoice(
        api,
        _record_id(vendor),
        _record_id(refs.fiscal_year),
    )
    invoice_id = _record_id(invoice)
    create_invoice_line(api, invoice_id, line_id, refs.fund)
    approve_and_pay_invoice(api, invoice_id)
    return PaidPublicationFixture(
        vendor_id=_record_id(vendor),
        material_type_name=str(refs.material_type["name"]),
        product_id=product_id,
        order_id=_record_id(order),
        line_id=line_id,
        invoice_id=invoice_id,
    )
