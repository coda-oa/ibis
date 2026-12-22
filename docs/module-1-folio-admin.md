---
icon: lucide/settings
---

# Module 1: FOLIO setup (administrator)

This guide is for administrators who configure the IBIS-to-FOLIO connection
and create the first Module 1 source. For the librarian-facing mapping
reference, sync button behaviour, warnings and dashboard semantics, see
[Module 1: FOLIO information provision](module-1-folio.md).

## FOLIO connection environment variables

FOLIO credentials are supplied through environment variables in the
application environment; they are never stored in the database or shown in
the portal. The variables are present as empty placeholders in
`.envs/.local/django.env` for the local Compose stack and in
`.envs/production/django.env` for production. Fill in:

```dotenv
FOLIO_BASE_URL=https://folio.example.org
FOLIO_TENANT=diku
FOLIO_USERNAME=<username>
FOLIO_PASSWORD=<password>
```

Optional variables:

```dotenv
IBIS_SOURCE_NAME=folio-diku
IBIS_MAPPING_FILE=config/ibis-mapping.yaml
IBIS_SCHEMA_FILE=docs/xsd/opencost_ibis.xsd
```

`IBIS_SOURCE_NAME` defaults to `folio-diku`. `IBIS_MAPPING_FILE` and
`IBIS_SCHEMA_FILE` default to the paths shown above. `IBIS_INSTITUTION_NAME`
is no longer used; the institution comes from Portal Settings.

Restart the application after changing environment variables. Missing
required `FOLIO_*` variables cause the sync to fail with a message naming the
missing variable.

## Portal settings

Before the first sync, open `/settings/` and save the home institution and
currency. See [Configure portal settings](module-1-folio.md#configure-portal-settings)
for the field reference. A sync without saved portal settings fails with
`portal settings are not configured`.

## Mapping file location and deployment

Module 1 reads its YAML mapping from the file at `IBIS_MAPPING_FILE`, by
default `config/ibis-mapping.yaml`. The mapping contents (publication types,
VAT adjustment IDs, contract tags and warnings) are documented in
[Map FOLIO values](module-1-folio.md#map-folio-values).

- In local development, edit the repository file `config/ibis-mapping.yaml`;
  the dev container bind-mount reads it directly.
- In the default production Compose setup, the mapping file is packaged into
  the image. If you edit it on the host, rebuild the image or mount the file
  into the container so the running container reads the updated mapping.
- A different mapping file can be passed to the management command with
  `--mapping <path>`.

## Initialize a Source and run the first sync

Apply migrations if they have not been applied yet:

```bash
uv run python manage.py migrate
```

Run the first sync from the repository root inside the application container:

```bash
uv run python manage.py sync_module1 --source folio-diku
```

In the production Compose stack, run it inside the `django` service:

```bash
docker compose -f compose.production.yml exec django \
    uv run python manage.py sync_module1 --source folio-diku
```

Use `--source` to choose the IBIS source name; if omitted, `IBIS_SOURCE_NAME`
is used, falling back to `folio-diku`. The command creates or updates the
`Source`, imports the first snapshot and prints the import counts and any
warnings.

Once a `Source` exists, librarians can use the **Sync** button on the Module 1
page (`/module-1/`) for subsequent syncs. The dashboard has no sync button
until the first `Source` exists.
