from ibis_folio.client import JsonObject
from ibis_folio.mapping import MappingConfig
from ibis_folio.snapshot import FolioSnapshot
from ibis_opencost.model import Institution

INSTITUTION = Institution(name="Example Library")
PUBLICATION_TYPE_BOOK = "book"
PUBLICATION_TYPE_JOURNAL = "journal"
MATERIAL_TYPE_BOOK = "book"
INSTANCE_TYPE_TEXT = "text"
LINE_ID = "line-1"
ORDER_ID = "order-1"
PO_LINE_NUMBER = "10000-1"
BOOK_TITLE = "Example book"
INSTANCE_TITLE = "Instance title"
INSTANCE_HRID = "in00000000001"
ISBN_VALUE = "9783110000000"
DOI_VALUE = "10.1234/example"
VENDOR_NAME = "Vendor 1"
INVOICE_ID = "invoice-1"
INVOICE_LINE_ID = "invoice-line-1"
INVOICE_NUMBER = "INV-1"
CURRENCY = "EUR"
INVOICE_DATE = "2026-01-15"
PAYMENT_DATE = "2026-01-20"
APPROVAL_DATE = "2026-01-01"
FISCAL_YEAR_CODE = "FY2026"
FISCAL_YEAR_START = "2026-01-01"
FISCAL_YEAR_END = "2026-12-31"
INVOICE_STATUS_PAID = "Paid"
ORDER_TYPE_ONE_TIME = "One-Time"
ORDER_TYPE_ONGOING = "Ongoing"
ISBN_TYPE_NAME = "ISBN"
DOI_TYPE_NAME = "DOI"
MODE_OF_ISSUANCE_MONOGRAPH = "monograph"
ISBN_TYPE_ID = "id-isbn"
DOI_TYPE_ID = "id-doi"
BOOK_MATERIAL_TYPE_ID = "mt-book"
TEXT_INSTANCE_TYPE_ID = "it-text"
MONOGRAPH_MODE_ID = "moi-monograph"
ORGANIZATION_ID = "org-1"
FISCAL_YEAR_ID = "fy-1"
INSTANCE_ID = "instance-1"
ENCUMBRANCE_ID = "encumbrance-1"
ENCUMBRANCE_STATUS_UNRELEASED = "Unreleased"
ENCUMBRANCE_STATUS_RELEASED = "Released"
CONTRACT_ID = "OP-1"
CONTRACT_ID_TYPE = "opencostid"
CONTRACT_PERIOD_START = "2026-01-01"
CONTRACT_PERIOD_END = "2026-12-31"
CONTRACT_ID_KEY = "contract-id"
CONTRACT_ID_TYPE_KEY = "contract-id-type"
CONTRACT_PERIOD_START_KEY = "contract-period-start"
CONTRACT_PERIOD_END_KEY = "contract-period-end"
CONTRACT_TAG_ID = f"ibis:{CONTRACT_ID_KEY}"
CONTRACT_TAG_ID_TYPE = f"ibis:{CONTRACT_ID_TYPE_KEY}"
CONTRACT_TAG_START = f"ibis:{CONTRACT_PERIOD_START_KEY}"
CONTRACT_TAG_END = f"ibis:{CONTRACT_PERIOD_END_KEY}"

DEFAULT_MAPPING = MappingConfig(
    publication_type={"material_type": {MATERIAL_TYPE_BOOK: PUBLICATION_TYPE_BOOK}},
    vat_adjustment_ids=frozenset(),
)

CONTRACT_TAGS = {
    "tagList": [
        f"{CONTRACT_TAG_ID}={CONTRACT_ID}",
        f"{CONTRACT_TAG_ID_TYPE}={CONTRACT_ID_TYPE}",
        f"{CONTRACT_TAG_START}={CONTRACT_PERIOD_START}",
        f"{CONTRACT_TAG_END}={CONTRACT_PERIOD_END}",
    ]
}


def line(**overrides: object) -> JsonObject:
    payload: JsonObject = {
        "id": LINE_ID,
        "purchaseOrderId": ORDER_ID,
        "poLineNumber": PO_LINE_NUMBER,
        "titleOrPackage": BOOK_TITLE,
        "isPackage": False,
        "instanceId": INSTANCE_ID,
        "details": {"productIds": [{"productId": ISBN_VALUE, "productIdType": ISBN_TYPE_ID}]},
        "physical": {"materialType": BOOK_MATERIAL_TYPE_ID},
        "tags": {"tagList": []},
    }
    payload.update(overrides)
    return payload


def order(**overrides: object) -> JsonObject:
    payload: JsonObject = {
        "id": ORDER_ID,
        "orderType": ORDER_TYPE_ONE_TIME,
        "approved": True,
        "vendor": ORGANIZATION_ID,
        "fiscalYearId": FISCAL_YEAR_ID,
        "approvalDate": f"{APPROVAL_DATE}T00:00:00.000+00:00",
        "tags": {"tagList": []},
    }
    payload.update(overrides)
    return payload


def invoice(**overrides: object) -> JsonObject:
    payload: JsonObject = {
        "id": INVOICE_ID,
        "folioInvoiceNo": INVOICE_NUMBER,
        "status": INVOICE_STATUS_PAID,
        "vendorId": ORGANIZATION_ID,
        "currency": CURRENCY,
        "invoiceDate": f"{INVOICE_DATE}T00:00:00.000+00:00",
        "paymentDate": f"{PAYMENT_DATE}T12:00:00.000+00:00",
        "fiscalYearId": FISCAL_YEAR_ID,
        "total": 100.0,
        "subTotal": 100.0,
        "adjustments": [],
    }
    payload.update(overrides)
    return payload


def encumbrance(
    line_id: str = LINE_ID,
    status: str | None = ENCUMBRANCE_STATUS_UNRELEASED,
) -> JsonObject:
    return {
        "id": ENCUMBRANCE_ID,
        "transactionType": "Encumbrance",
        "encumbrance": {
            "sourcePoLineId": line_id,
            "status": status,
        },
    }


def invoice_line(**overrides: object) -> JsonObject:
    payload: JsonObject = {
        "id": INVOICE_LINE_ID,
        "invoiceId": INVOICE_ID,
        "poLineId": LINE_ID,
        "total": 100.0,
        "subTotal": 100.0,
        "adjustments": [],
        "adjustmentsTotal": 0.0,
    }
    payload.update(overrides)
    return payload


def snapshot(
    *,
    order_lines: tuple[JsonObject, ...] = (line(),),
    composite_orders: tuple[JsonObject, ...] = (order(),),
    organizations: tuple[JsonObject, ...] = ({"id": ORGANIZATION_ID, "name": VENDOR_NAME},),
    invoices: tuple[JsonObject, ...] = (invoice(),),
    invoice_lines: tuple[JsonObject, ...] = (invoice_line(),),
    encumbrances: tuple[JsonObject, ...] = (),
    instances: tuple[JsonObject, ...] = (
        {
            "id": INSTANCE_ID,
            "title": INSTANCE_TITLE,
            "hrid": INSTANCE_HRID,
            "identifiers": [],
            "instanceTypeId": TEXT_INSTANCE_TYPE_ID,
            "modeOfIssuanceId": MONOGRAPH_MODE_ID,
        },
    ),
    acquisition_methods: tuple[JsonObject, ...] = (),
    material_types: tuple[JsonObject, ...] = (
        {"id": BOOK_MATERIAL_TYPE_ID, "name": MATERIAL_TYPE_BOOK},
    ),
    instance_types: tuple[JsonObject, ...] = (
        {"id": TEXT_INSTANCE_TYPE_ID, "name": INSTANCE_TYPE_TEXT},
    ),
    identifier_types: tuple[JsonObject, ...] = (
        {"id": ISBN_TYPE_ID, "name": ISBN_TYPE_NAME},
        {"id": DOI_TYPE_ID, "name": DOI_TYPE_NAME},
    ),
    modes_of_issuance: tuple[JsonObject, ...] = (
        {"id": MONOGRAPH_MODE_ID, "name": MODE_OF_ISSUANCE_MONOGRAPH},
    ),
    statistical_codes: tuple[JsonObject, ...] = (),
    acquisition_units: tuple[JsonObject, ...] = (),
    fiscal_years: tuple[JsonObject, ...] = (
        {
            "id": FISCAL_YEAR_ID,
            "code": FISCAL_YEAR_CODE,
            "periodStart": f"{FISCAL_YEAR_START}T00:00:00.000+00:00",
            "periodEnd": f"{FISCAL_YEAR_END}T23:59:59.000+00:00",
        },
    ),
    warnings: tuple[str, ...] = (),
) -> FolioSnapshot:
    return FolioSnapshot(
        order_lines=order_lines,
        composite_orders=composite_orders,
        organizations=organizations,
        invoices=invoices,
        invoice_lines=invoice_lines,
        encumbrances=encumbrances,
        instances=instances,
        acquisition_methods=acquisition_methods,
        material_types=material_types,
        instance_types=instance_types,
        identifier_types=identifier_types,
        modes_of_issuance=modes_of_issuance,
        statistical_codes=statistical_codes,
        acquisition_units=acquisition_units,
        fiscal_years=fiscal_years,
        warnings=warnings,
    )


def contract_line(**overrides: object) -> JsonObject:
    values: dict[str, object] = {"tags": CONTRACT_TAGS}
    values.update(overrides)
    return line(**values)


def contract_order(**overrides: object) -> JsonObject:
    values: dict[str, object] = {"orderType": ORDER_TYPE_ONGOING}
    values.update(overrides)
    return order(**values)
