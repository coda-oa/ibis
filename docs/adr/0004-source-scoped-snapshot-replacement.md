# Module 1 sync replaces snapshots per source

**Status:** Accepted  
**Date:** 2026-11-16

## Context

FOLIO is the leading source for Module 1 data; IBIS is a pure projection. No
one edits Module 1 data in the portal. A sync could update existing rows via
upsert or fully replace a source's dataset. Upsert would require source
identities and additional bookkeeping; the XML deliberately carries no
`source_ref`. At the same time, multiple sources (FOLIO, CODA, others) must
remain independent.

## Decision

Each sync fully replaces the active import of a single `Source`:

- Within a transaction, the normalized rows of that source's previous active
  import are deleted.
- The previous `Import` receives `status=replaced`; its raw XML remains as
  history.
- A new `Import` with `status=active` and the current raw XML is created and
  normalized.
- Invalid XML stores nothing; the previous active import remains unchanged.
- Other sources are not touched.
- Row identities across runs are not part of the contract. Reports reference
  filters and business keys, not database IDs.

## Considered alternatives

- **Upsert:** rejected because source identities, deletions, and ordering or
  conflict cases add complexity, and the XML provides no stable source ID.
- **Global replace across all sources:** rejected because syncing one source
  would delete data from other sources.
- **Current rows only without raw XML history:** rejected because
  traceability and recoverability would be lost.

## Consequences

- The sync is deterministic, idempotent, and self-healing.
- Database IDs change on every run; stored reports and filters must not
  reference row IDs.
- Raw XML grows with import history and can be archived later.
- The more expensive delete/insert path is acceptable for the Module 1 scope;
  a later optimization affects only the store step, not the plugin/XML
  contract.
