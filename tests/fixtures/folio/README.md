# FOLIO fixtures

Curated test data, these files are maintained manually.

- Treat each file as a frozen FOLIO API response: same collection key and shape.
- Organization records contain only `id`, `name`, and `code`; contact,
  address, account, and EDI credential fields are not stored.
- FOLIO user references (`createdByUserId`, `approvedById`, `selector`, …) are
  omitted; fund codes that contain personal names use stable aliases
  (`FUND-A`, `FUND-B`).
- Add records by editing an existing file or adding a file for a collection
  already listed in `ibis_folio/endpoints.py`. Keep IDs and foreign keys
  consistent across files.
- `MANIFEST.json` records record counts and pagination warnings at capture
  time; update the counts when records are added or removed.
