# Use openCost `publication` and `contract` with a conformance-first profile

**Status:** Accepted  
**Date:** 2026-12-10

## Context

The openCost discussion established that Module 1 acquisition costs should use
the existing openCost entities:

- `publication` is an individual item (book, journal issue, AV medium,
  database package, …).
- `contract` is an agreement over a period (subscription, licence, package,
  pledge, …).

The previous `resource` extension (ADR 0002, removed; see git history)
duplicated the invoice and cost structure and split IBIS from the community
model. IBIS has proposed additional acquisition fields to openCost. This
decision does not depend on their acceptance: only fields in the current
exchange schema and the Internal_format booking fields are part of the
profile.

The openCost `Internal_format` carries the booking fields needed for FOLIO
(`cost_centre`, `gl_account`, `paying_unit`, `transfer_reference`,
`payment_status`, `payment_method`, `payment_model`). Its current branch is an
older fork of `main`, lacks `opencostid`, ISBN/ISSN/local primary identifiers,
`host_item` and optional `isPartOf`, and its XSD does not compile because it
extends `xs:all` through `xs:redefine`. The `mcr-mods-opencost-plugin` XSD is
an even older MODS-specific fork and also does not compile.

## Decision

Module 1 uses a **conformance-first** openCost profile based on the pinned
openCost `main` snapshot vendored under `docs/xsd/upstream/opencost-main/`,
plus the Internal_format booking fields:

- `publication` and `contract` are the only cost-bearing entities; the
  `resource` entity is removed.
- `docs/xsd/opencost_ibis.xsd` becomes a valid, vendored profile. It copies
  the pinned `main` types in full and adds the internal booking fields
  directly; it does not use `xs:redefine`.
- Internal booking fields are optional. FOLIO does not supply GL accounts,
  and a book purchase does not fit `payment_model=article-based`.
- The profile contains **no unapproved acquisition fields**:
  `medium`, `scope`, `funded_unit`, `resource_type`, `mechanism`, `vendor`,
  `access_model`, `quantity`/`unit`, `amounts_reserved`, and
  `cost_type=acquisition` are not part of this profile.
- Internal pilot fields (`manuscript_id`, `categories`, `approval`,
  `eligible`) and `funded_unit` are outside the Module 1 profile.
- Acquisition payments use the existing vocabularies:
  `publication/cost_type=other` for item purchases; `contract/cost_type=read`
  for subscriptions and access licences; `service fee` for service or
  lump-sum agreements; `vat` for tax lines.
- Unrepresentable records are rejected, not coerced: a contract without
  `ESAC`/`opencostid`, an open-ended contract without `participation/to`, or
  an invoice without a reliable net/VAT split is reported as not
  representable. The writer must not emit an invalid contract or treat a gross
  FOLIO total as a net openCost amount.
- The extraction rules (D1–D3) and the FOLIO fixtures remain valid; only the
  XML target changes.

## Considered alternatives

- **Extend openCost with a `resource` entity (the removed ADR 0002):** dropped.
  It duplicated invoice/cost semantics and the community direction is to use
  `publication`/`contract`.
- **Add an IBIS-local acquisition block now:** rejected. It would create a
  private dialect without an accepted openCost field; a local extension
  requires a new ADR.
- **Use the Internal_format branch unchanged:** rejected. It is an older fork,
  is not a superset of `main`, and its XSD does not compile.
- **A separate IBIS XML format:** rejected. It would break openCost
  compatibility and reuse by other institutions.

## Consequences

- `ibis_opencost` moves from `ResourceData` to `PublicationData` and
  `ContractData`, using the existing openCost cost types.
- The XML writer, portal importer, XSD parity tests, and plan tasks 8–15 must
  target `publication`/`contract` instead of `resource`.
- Module 1 cannot report `medium`, `scope`, `resource_type`, `mechanism`,
  `vendor`, `access_model`, `quantity`, or reservations while this profile
  stays strict.
- Contracts without `ESAC`/`opencostid`, open-ended contracts without a
  period end, and invoices without a reliable net/VAT split are rejected with
  warnings rather than coerced into valid-looking XML.
- Upstream decisions do not silently change this profile. Rebasing the
  vendored schema or adding a local extension requires a new ADR.
- FOLIO fixtures and extraction tests stay usable; only mapped output and the
  target contract change.
