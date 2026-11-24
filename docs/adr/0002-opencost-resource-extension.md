# Extend openCost with a `resource` entity

**Status:** Accepted  
**Date:** 2026-11-11

## Context

The official openCost schema models publication costs (`publication`) and
transformative agreements (`contract`). Module 1 acquisition costs (journals,
books, databases, subscription licenses, etc.) cannot be represented with
these entities: the gap analysis counts only one of 29 leaf elements as
directly covered. A proprietary IBIS format would break the connection to the
openCost community and the planned generic openCost interface.

## Decision

IBIS extends openCost additively with the `resource` entity:

- The target namespace remains `https://opencost.de`; the official
  `opencost.xsd` and `opencost_types.xsd` files remain unchanged.
- The extension lives in `docs/xsd/opencost_ibis.xsd` and includes the official
  schemas.
- The cost structure of `resource` mirrors `contract` (`invoice_group`,
  `invoices_period`, `invoice`, `amounts_paid`, `amount_paid`); the vocabulary
  is named `resource_cost_type_vocab`.
- The schema is the interface contract for FOLIO and later acquisition
  sources. The extension is intended as feedback to the openCost community.

Design and rationale:
`docs/plans/2026-11-11-ibis-opencost-resource-extension.md`.

## Considered alternatives

- **Reuse `publication` or `contract`:** rejected because acquisition data
  does not fit structurally and information would be lost.
- **A separate IBIS format:** rejected because it would hinder openCost
  compatibility and reuse by other institutions.
- **Extend only openCost `Internal_format`:** rejected because Module 1 must
  also represent public cost data and the extension should eventually go
  upstream.

## Consequences

- The XML extends the official openCost standard; validation must use
  `opencost_ibis.xsd`, not only `opencost.xsd`.
- Plugin and portal share the same vocabulary; schema changes must be covered
  by XSD parity tests.
- The extension is not yet an official openCost standard and must be aligned
  with the community.
