# Django RAPID architecture for the IBIS portal

**Status:** Accepted  
**Date:** 2026-10-20

## Context

The IBIS portal is a Django application that consolidates data from multiple
library systems for the information budget. The migration to RAPID is evidenced
by commit `38312b3` dated 2026-10-20. A conventional Django app structure would
mix models, views, and business logic vertically; model methods would absorb
query and projection logic, and app boundaries would become expensive to move
later. RAPID separates these concerns horizontally.

## Decision

The portal follows the Django RAPID architecture:

- `config/data/` contains only the Django app with models and migrations.
  Models live under `config/data/models/`, one file per model, and are
  re-exported from `config/data/models/__init__.py`.
- `config/actions/` contains effectful business logic and system integration:
  import, normalization, FOLIO sync, and adapters.
- `config/readers/` contains query and projection logic without side effects.
- `config/interfaces/` contains HTTP views, URLs, templates, and management
  commands. These interfaces delegate to actions or readers.
- `config/data` and `config/interfaces.management_commands` are Django apps.
  `config.interfaces.http` remains installed as long as templates and static
  files are loaded through Django app discovery.
- Models remain declarative: fields, `Meta`, constraints, and `__str__`; no
  business logic or relationship traversal in model methods.

The RAPID specification is authoritative:
<https://www.django-rapid-architecture.org/structure/>

## Considered alternatives

- **Conventional Django apps per feature:** rejected because models, views,
  and business logic would be mixed and app boundaries would be hard to
  reverse.
- **Business logic in model methods:** rejected because of model bloat, hidden
  queries, and poor testability.
- **Service classes:** not adopted as a default; RAPID actions and readers are
  plain functions with clear interfaces.

## Consequences

- New functionality is classified by layer, not by Django app.
- Database access and projections remain discoverable and testable.
- Models and migrations remain stable; the `data` app boundary is a
  deliberate, central decision.
- Management commands live in the interface layer and require their own entry
  in `INSTALLED_APPS`.
