---
icon: lucide/library
---

# Module 1: FOLIO information provision

Module 1 imports acquisition data from a FOLIO instance into IBIS. IBIS reads
FOLIO orders, invoices, invoice lines and reference data, maps them to the
IBIS openCost XML extension, validates the XML and stores the resulting
projection for the Module 1 dashboard.

A sync always reads the current FOLIO snapshot and replaces the stored
projection of its `Source`; it does not merge new records into an old
projection. Only invoices with the FOLIO status `Paid` contribute cost data.

This guide is for using Module 1 and maintaining the FOLIO mapping. Installing
the FOLIO connection and creating the first source is an administrator task;
see [Module 1: FOLIO setup (administrator)](module-1-folio-admin.md).

## Prerequisites

Before Module 1 can sync, an administrator must configure the FOLIO
connection, save the portal settings and initialize at least one `Source`.
See [Module 1: FOLIO setup (administrator)](module-1-folio-admin.md). If no
source exists, the Module 1 page shows no sync button.

## Configure portal settings

Open **Settings** in the IBIS navigation (`/settings/`) and save the home
institution and display currency. The settings are a singleton and are stored
in the database; changes apply to subsequent syncs.

| Field | Meaning |
|---|---|
| Home institution name | Name of the paying/home institution written to the openCost XML `institution` element. |
| Home institution name type | OpenCost name type, e.g. `full` or `short`. |
| Home institution ID value | Optional identifier for the institution, e.g. a ROR identifier. |
| Home institution ID type | Identifier vocabulary: `ror`, `isni` or `ringgold`. Set together with the ID value. |
| Home currency | Three-letter ISO currency code, e.g. `EUR`. |

Portal settings must be configured before the first sync. A sync without
saved portal settings fails with `portal settings are not configured`.

## Map FOLIO values

Module 1 reads its mapping from the YAML file at `IBIS_MAPPING_FILE`, by
default `config/ibis-mapping.yaml`. A different file can be passed to the
management command with `--mapping`.

A minimal mapping looks like:

```yaml
publication_type:
  statistical_code: {}
  mode_of_issuance: {}
  instance_type: {}
  material_type:
    Book: book
    Journal: journal
vat:
  adjustment_ids: []
```

### Publication types

Publication types are resolved in this order:

1. an explicit `ibis:publication-type=<value>` tag on the PO line or order;
2. `statistical_code`;
3. `mode_of_issuance`;
4. `instance_type`;
5. `material_type`.

The first configured match wins. Source names are matched after trimming
whitespace and ignoring case. Targets must be valid COAR publication-type
values accepted by the XML schema (for example `book` or `journal`); see
`docs/xsd/opencost_types_ibis.xsd` for the complete enumeration.

Conflicting tags, conflicting targets at one level, or a record without a
resolvable publication type produce a warning and skip the publication;
IBIS never guesses a type.

### VAT adjustments

`vat.adjustment_ids` lists the FOLIO invoice adjustment IDs that represent
VAT. FOLIO does not provide an invoice-level tax rate; only explicitly mapped
adjustments are treated as VAT. Adjustment descriptions are free text and are
not used as keys because they are not unique.

Line-level adjustments apply to their own invoice line. An invoice-level
adjustment can only be allocated to multiple lines when FOLIO marks it as
prorated. An unmapped adjustment makes the affected invoice unrepresentable:
IBIS emits an `unsupported adjustment` warning and skips the invoice instead
of guessing a VAT amount.

## Syncing from the Module 1 page

Once an administrator has initialized a `Source` (see
[Module 1: FOLIO setup (administrator)](module-1-folio-admin.md)), the Module 1
page (`/module-1/`) shows a **Sync** button for each source. Pressing it sends a
`POST` request to `/module-1/sync/`, runs the same pipeline synchronously and
redirects back to the page with success, error or warning messages. The
dashboard has no sync button until the first `Source` exists.

A source-scoped advisory lock prevents two simultaneous syncs for the same
source; a second request receives a `sync already in progress` error message.

## What is imported

### Publications and contracts

A paid PO line is routed to:

- **contract** when the order type is `Ongoing` or the PO line is a package;
- **publication** otherwise.

Contracts are strict: an ongoing/package line needs the FOLIO tags

- `ibis:contract-id=<value>`
- `ibis:contract-id-type=opencostid` or `ESAC`
- `ibis:contract-period-end=YYYY-MM-DD`

and optionally `ibis:contract-period-start=YYYY-MM-DD`. Without the start
tag, the fiscal-year start or the order approval date is used. Missing or
invalid tags, an unsupported ID type, or a period ending before it starts
produce a warning and skip the contract; IBIS never invents a contract ID.

Publications prefer a DOI or ISBN as primary identifier; otherwise another
supported identifier type or bibliographic title/publisher information is
used. Publication cost type defaults to `other` and contract cost type
defaults to `read`. Optional cost-type tags on the PO line or order override
the default:

- `ibis:publication-cost-type=<value>` (for example `gold-oa`, `hybrid-oa`,
  `page charge`, `other`);
- `ibis:contract-cost-type=<value>` (for example `read`, `publish`,
  `publish and read`, `service fee`).

See `ibis_opencost/vocab.py` for the complete vocabularies.

### Costs, VAT and dates

- `AmountPaid.amount` is the net line amount (FOLIO invoice line `subTotal`).
- `AmountPaid.vat` is the sum of mapped VAT adjustments allocated to the line.
- `Invoice.amount_invoice` is the gross FOLIO invoice `total`.
- VAT is stored separately from net cost, not as a second cost row.
- Contract invoice groups are built from the FOLIO fiscal year code and its
  start/end period.
- Reservations and unreleased encumbrances are not exported as rows; an
  unreleased encumbrance produces a warning.

### Dashboard grouping

The dashboard shows only active imports. Currency totals are grouped by
currency, and publication types are also grouped by currency. The same
publication type can therefore appear in more than one row if books or
journals are purchased in different currencies.

## Warnings and troubleshooting

| Message / symptom | Meaning and action |
|---|---|
| `portal settings are not configured` | Save the settings page (`/settings/`) before syncing. |
| `missing required environment variable: FOLIO_...` | Administrator task: add the variable to the environment file and restart the container; see the [administrator guide](module-1-folio-admin.md). |
| `missing publication type` | Add a mapping entry for the material/instance/statistical value, or set an `ibis:publication-type` tag. |
| `conflicting publication types ...` | Remove conflicting tags or mapping targets for the same record. |
| `missing contract tag(s): ...` | Add the required `ibis:contract-*` tags to the PO line or order. Ongoing/package lines without them are skipped. |
| `invalid contract-id-type`, `invalid contract-period-end`, `contract period ends before it starts` | Correct the contract tags; only `opencostid` and `ESAC` are accepted and dates must be valid ISO dates. |
| `invoice ...: unsupported adjustment` | Add the adjustment ID to `vat.adjustment_ids` if it represents VAT. Otherwise the invoice cannot be represented in the current mapping and is skipped. |
| `invoice ...: cannot allocate VAT` / `cannot prorate VAT` | Use line-level adjustments or a prorated invoice-level adjustment; a non-prorated invoice-level adjustment on multiple lines cannot be split reliably. |
| `unreleased encumbrance is not representable; skipped` | Informational warning; reservations/encumbrances are outside the Module 1 export. |
| `line ...: missing primary identifier` | Ensure the PO line has a supported identifier or the order has a vendor/publisher for bibliographic fallback. |
| `line ...: missing purchase order` | The PO line has no matching order in the FOLIO snapshot. |
| `sync already in progress` | Another sync for the same source is running; wait and retry. |

The sync button always reports warnings from the builder and importer in the
page messages. The raw XML and import history are retained in IBIS; only the
active import for each source appears in the dashboard.

