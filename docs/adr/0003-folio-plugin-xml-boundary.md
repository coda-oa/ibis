# FOLIO integration as a Django-free plugin with an XML contract

**Status:** Accepted  
**Date:** 2026-11-16

## Context

FOLIO does not support openCost. The translation of FOLIO orders, PO lines,
invoices, and finance transactions into the IBIS openCost schema could happen
directly in the Django portal or in a separate plugin. The project proposal
(AP 3.2) requires a separate, documented plugin that can serve as a reference
for further data sources. At the same time, the portal should retain a generic
openCost interface.

## Decision

The FOLIO integration is implemented as an independent, **Django-free**
`ibis_folio/` package:

- `ibis_folio/` contains the FOLIO client, mapping, snapshot, XML writer, and
  CLI/pipeline; it imports neither Django nor portal code.
- The openCost XML document with `publication` and `contract` entities is the
  only interface contract between plugin and portal. The plugin validates
  before output; the portal validates again on ingest against the IBIS
  openCost profile `opencost_ibis.xsd`.
- The mapping in the plugin is the anti-corruption layer: FOLIO terms and
  structures end there; the XML writer and portal only know the
  openCost `publication`/`contract` language.
- The portal imports the XML through an importer in `config/actions/` into the
  domain model. Only `config/actions/folio_adapter.py` imports concrete
  `ibis_folio` types.
- The plugin can later be extracted as a separate package or as a file/URL
  integration without a rewrite.

## Considered alternatives

- **Integrate FOLIO directly in the Django portal:** rejected because FOLIO
  semantics would leak into views/models and the plugin would not be
  independently testable or reusable.
- **Shared Django models for plugin and portal:** rejected because the plugin
  would then need to know Django and the portal database.
- **Plugin writes directly to the portal database:** rejected because the XML
  contract and the generic openCost interface would disappear.

## Consequences

- Plugin and portal have separate test and dependency boundaries.
- Changes to the XML contract affect both sides and require XSD validation as
  well as fixture/integration tests.
- The plugin initially remains in the IBIS repository but can be extracted as
  an independent package.
