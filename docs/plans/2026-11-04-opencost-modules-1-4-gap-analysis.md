# openCost vs. Referenzmodell Module 1 & 4 — Gap Analysis

Date: 2026-11-04
Companion to `2026-11-03-opencost-internal-format-analysis.md` (Module 2).
Context: IBIS covers three modules of the Transform2Open Referenzmodell, with
three planned sources: FOLIO → Module 1, CODA → Module 2, AP-4 app → Module 4.
This document compares the official openCost schema (branch `main`) and the
internal format (branch `Internal_format`) against the needs of Module 1 and
Module 4.

Sources:
- https://github.com/opencost-de/opencost/tree/main
- https://github.com/opencost-de/opencost/tree/Internal_format/
- Meistring et al. (2025): Modulares Referenzmodell für das Informationsbudget
  (zenodo.13828013)

Reminder of what the openCost schema models: two entities only —
`publication` (DOI/bibliographic-identified article + invoices, 12 publication
cost types) and `contract` (transformative agreement, `opencostid`/`ESAC`
identifier, `invoice_group`s with `invoices_period`, contract cost types
publish / read / publish and read / service fee / vat). The internal format is
a strict superset of this (publication + amount_paid extensions only).

## 1. Module 1: "Ausgaben für Informationsversorgung" (~29 leaf elements)

Full module structure (Referenzmodell pp. 11–12):

```
Bücher: Einzelkauf (print), Einzelkauf (elektronisch),
        Einzellizenzierung (elektronisch),
        Lizenzierung Aggregator-Datenbank Bücher,
        Paketkauf (elektronisch), Paketlizenzierung (elektronisch, lokal/konsortial),
        Pay-per-View-Kosten, Pledging Bücher
Datenbanken: Lizenzierung Campus-/Einrichtungsweit (lokal/konsortial),
             Lizenzierung mit persönlicher Identifizierung (personengebunden)
Zeitschriften (nur lesen): Einzelexemplarkauf (print),
        Einzellizenzierung (elektronisch, lokal/konsortial),
        Lizenzierung Aggregator-Datenbank-Zeitschriften,
        Paketlizenzierung (elektronisch, lokal/konsortial),
        Pay-per-View-Kosten (elektronisch), Pledging Zeitschriften,
        Read-Komponente Publish and Read-Verträge (elektronisch),
        Subscribe to Open (elektronisch), Subskriptionsverträge (print)
Fernleihe/Dokumentlieferung: Bücher, Zeitschriftenartikel, sonstige Medien
Sonstige Medien/Dienste: AV-Medien, Loseblattausgaben, Mikroformen,
        Verbrauchsliteratur, Zeitungen
Pauschal erfasste Kosten Informationsversorgung (z.B. Buchreparaturen)
Lokalspezifische Ausgaben Informationsversorgung
```

### 1.1 Structural mismatch

The acquisition (Erwerbung) data of Module 1 is **resource- and item-level**:
it needs entities for journals, books, databases, media types, vendors,
subscription periods, local vs. consortial scope, and per-usage mechanisms
(pay-per-view, pledging). openCost has no such entity: no resource, no
subscription, no vendor field, no usage/cost-mechanism construct, no local/
consortial distinction, and no item-level cost without a DOI.

### 1.2 Coverage table

| Module 1 element | openCost main | internal format |
|---|---|---|
| Read-Component P&R-Verträge (elektronisch) | **direct** — `contract` with `cost_type=read` / `publish and read` (splittable per `amount_paid`, covers the 50/50 note) | direct (+ `payment_model`) |
| Subscribe to Open | not possible — S2O pledges are per journal/issue, no DOI, no resource entity; a pseudo-`contract` would fail the `primary_identifier` constraint (`opencostid`/`ESAC` only) | not possible |
| all 8 book elements | **not possible** — no resource/item entity | **not possible** |
| both 2 database elements | **not possible** — no database/resource entity, no local/consortial flag | **not possible** |
| remaining 8 journal elements (print subs, single/pack/licensing, Ppv, pledging) | **not possible** | **not possible** |
| Fernleihe/Doklieferung (3) | **not possible** | **not possible** |
| sonstige Medien/Dienste (5) | **not possible** | **not possible** |
| Pauschale Informationsversorgung | **not possible** (no budget-level lump-sum construct) | **not possible** |
| lokalspezifisch | **not possible** (no free text) | `comment` on `amount_paid` helps only for the P&R-contract part |

**Score: 1/29 direct + 0 feasible. Both schemas identical (1/29).** The
internal format adds nothing for Module 1 (its extensions are
publication/amount_paid only).

### 1.3 Strategic impact

AP 3.2 plans a FOLIO plugin that maps into the openCost-Metadatenschema. As
the schema stands, that mapping is essentially **vacuous** for acquisition
data — Erwerbung is structurally out of openCost's scope. This should be
raised early in the project because options depend on it:

1. **Upstream (big ask, long lead time):** propose a first-class
   resource/acquisition dimension in openCost (sketch in §3 below), using the
   Referenzmodell's own vocabulary.
2. **IBIS-side (recommended first step):** do not force FOLIO data into
   openCost types. Define an **IBIS-internal extension format** in the same
   spirit as `opencost_types_intern.xsd` (same target namespace, same
   root/ID/date/currency conventions, plus the missing entities) so all three
   modules share one data plane, openCost-native data stays fully
   interchangeable, and generic parts can be donated upstream after
   production soaks.

## 2. Module 4: "Ausgaben für Infrastrukturen und Betrieb" (~27 leaf elements)

Full module structure (Referenzmodell pp. 14–15):

```
Infrastrukturen:
  Bibliotheksmanagementsystem (Betrieb/Wartung technisch)
  Bibliotheksmanagementsystem extern gehostet
  Forschungsinformationssystem, Hochschulbibliographie
  OJS intern / OJS extern gehostet
  Repositorium intern gehostet (Forschungsdaten / Text / Misch)
  Repositorium extern gehostet (Forschungsdaten / Text / Misch)
Software:
  Bildbearbeitung, Literaturverwaltung, Büroanwendungen, Pauschale sonstige Software
Universitätsverlag (Betrieb/Wartung), Plattformen (wenn abweichend)
Bibliotheksausstattung und -hardware (Anschaffung, Betrieb, Wartung technisch):
  Kopierer, Kompaktmagazinanlagen, Mobiliar, PCs/Clients,
  Speicherkapazitäten, Reproduktiongeräte, Pauschale Kleingeräte/Arbeitsmittel
Lokalspezifische Ausgaben Lizenzierung, Betrieb, Wartung (ohne Personal)
```

### 2.1 Structural mismatch

openCost models *payments for publications and agreements*. It has no concept
of an **asset**: nowhere to express asset class (LMS, repository, OJS, FIS,
software, hardware), intern vs. extern-hosted location, acquisition vs.
operation vs. maintenance cost kind, or budget-level lump sums.

### 2.2 Coverage

**Score: 0/27 in both schemas.** The only possible *stretch*: external
hosting (the Referenzmodell explicitly frames it as Werkvertrag, e.g.
"Repositorium extern gehostet") could be shoehorned into a `contract` with
`cost_type=service fee` — but the asset identity would have to live in the
human-readable `contract_name`, and the `primary_identifier` constraint
(`opencostid`/`ESAC`) does not fit. That is data loss wearing a schema's
clothes; not recommended.

### 2.3 Recommendation

AP 4 already plans a standalone app. Have it speak a dedicated
**infrastructure-cost format** (IBIS-internal for now, openCost-conformant
conventions, own entity types — sketch in §3). Upstream proposal priority for
Module 4 should be deliberately **low**: it is the most institution-specific
module (the Referenzmodell says so itself); let it standardize slowly.

## 3. Discussion-draft XSD outlines (for the openCost conversation)

Conventions: same target namespace `https://opencost.de`, same
`non_empty_string` / `date_format` / `currency` types, added as new members
of a `data_type` `xs:choice` (additive), in the same extension style as
`opencost_types_intern.xsd`. Values below derive from the Referenzmodell.

### 3.1 `resource` (addresses Module 1)

```xml
<xs:complexType name="resource_type">
  <xs:all>
    <xs:element name="resource_name" type="non_empty_string" />
    <xs:element name="resource_identifiers" type="resource_identifiers_type" minOccurs="0" />
    <!-- ezb / ISSN / ISBN / local id ... -->
    <xs:element name="resource_type" type="resource_classification" />
    <!-- enum: journal | book | database | aggregator | repository
               | other media (AV, microform, newspaper, ...) | service -->
    <xs:element name="vendor" type="non_empty_string" minOccurs="0" />
    <xs:element name="scope" type="resource_scope" minOccurs="0" />
    <!-- enum: local | consortial -->
    <xs:element name="institution" type="institution_type" />
    <xs:element name="cost_data" type="resource_cost_data_type" />
  </xs:all>
</xs:complexType>

<xs:complexType name="resource_cost_data_type">
  <xs:sequence>
    <xs:element name="cost_period" maxOccurs="unbounded">
      <xs:complexType>
        <xs:all>
          <xs:element name="period"> <!-- invoices_period-style from/to -->
          <xs:element name="cost" maxOccurs="unbounded">
            <!-- currency, amount, vat, cost_element (enum below),
                 quantity (for Ppv), unit (e.g. access, copy) -->
        </xs:all>
      </xs:complexType>
    </xs:element>
  </xs:sequence>
</xs:complexType>

<xs:simpleType name="resource_cost_element">
  <!-- maps 1:1 to the Referenzmodell's leaf categories -->
  <xs:enumeration value="one-off purchase" />   <!-- Einzelkauf/-exemplarkauf -->
  <xs:enumeration value="single license" />     <!-- Einzellizenzierung -->
  <xs:enumeration value="package purchase" />   <!-- Paketkauf -->
  <xs:enumeration value="package license" />    <!-- Paketlizenzierung, inkl. Aggregator -->
  <xs:enumeration value="subscription" />       <!-- Subskriptionsverträge (print) -->
  <xs:enumeration value="pay-per-view" />
  <xs:enumeration value="pledge" />             <!-- Pledging / S2O-Beiträge -->
  <xs:enumeration value="personal license" />   <!-- personengebundene Lizenz -->
  <xs:enumeration value="service fee" />        <!-- Fernleihe/Dokumentlieferung, sonstige Dienste -->
  <xs:enumeration value="lump sum" />
  <xs:enumeration value="other" />
</xs:simpleType>
```

Notes:
- `cost_element` values deliberately mirror the Referenzmodell's wording, so
  Module 1 reporting comes out of the box.
- P&R *read* coverage stays in `contract` (existing); a `resource` could later
  carry a `part_of_contract` pointer if title-level P&R attribution is wanted.
- This is the biggest modeling step; propose it as a concept note first, with
  the Referenzmodell (zenodo.13828013) as the vocabulary source.

### 3.2 `infrastructure` (addresses Module 4)

```xml
<xs:complexType name="infrastructure_type">
  <xs:all>
    <xs:element name="name" type="non_empty_string" />
    <xs:element name="asset_class" type="infrastructure_asset_class" />
    <!-- enum: library management system | research information system |
               open journal system | repository | university press |
               software | hardware | platform | other -->
    <xs:element name="asset_subtype" type="non_empty_string" minOccurs="0" />
    <!-- e.g. repository type: research data / text / mixed -->
    <xs:element name="location" type="infrastructure_location" minOccurs="0" />
    <!-- enum: internal | external -->
    <xs:element name="institution" type="institution_type" />
    <xs:element name="cost_data" type="infrastructure_cost_data_type" />
  </xs:all>
</xs:complexType>

<xs:complexType name="infrastructure_cost_data_type">
  <xs:sequence>
    <xs:element name="cost_period" maxOccurs="unbounded">
      <xs:complexType>
        <xs:all>
          <xs:element name="period"> <!-- from/to, invoices_period-style -->
          <xs:element name="cost" maxOccurs="unbounded">
            <!-- currency, amount, vat, plus: -->
          </xs:element>
        </xs:all>
      </xs:complexType>
    </xs:element>
  </xs:sequence>
</xs:complexType>

<xs:simpleType name="infrastructure_cost_kind">
  <xs:enumeration value="acquisition" />   <!-- Anschaffung -->
  <xs:enumeration value="operation" />     <!-- Betrieb -->
  <xs:enumeration value="maintenance" />   <!-- Wartung (technisch) -->
  <xs:enumeration value="service fee" />   <!-- extern gehostet/Werkvertrag -->
  <xs:enumeration value="license" />
  <xs:enumeration value="lump sum" />      <!-- Pauschale -->
  <xs:enumeration value="other" />
</xs:simpleType>
```

Notes:
- The intern/extern distinction is a first-class `location` value, not
  encoded in the name.
- Personnel costs are explicitly out of scope (Module 5 owns those); `cost_kind`
  therefore carries no personnel value — matches the Referenzmodell's
  "ausschließlich Sachkosten".

## 4. Overall picture

| Module | IBIS source | openCost main | internal format | path |
|---|---|---|---|---|
| 1 Informationsversorgung | FOLIO | **1/29** | 1/29 | `resource` entity — IBIS-internal extension now, upstream concept note later |
| 2 Publikationsproduktion | CODA | 11/19 | 11/19 + bookkeeping + funding source | use internal format (see prior doc); small enum/field proposals upstream |
| 4 Infrastrukturen & Betrieb | AP-4 app | **0/27** | 0/27 | dedicated `infrastructure` format, openCost conventions, low upstream priority |

Summary for the openCost conversation: Module 2 justifies the partnership;
Modules 1 and 4 show the exchange format's real scope limit. Conversation
starters, in priority order:

1. Small additive `amount_paid`/`publication` fields and cost-type enum
   values (`data publication charge`, `excess charge`,
   `monograph processing charge`, `funding_source`, `comment`,
   `payment_status`, `payment_method`, `manuscript_id`) — see
   `2026-11-03-opencost-internal-format-analysis.md`.
2. Concept note: a `resource`/acquisition dimension (sketch §3.1), grounded
   in the Referenzmodell vocabulary.
3. Concept note: an `infrastructure` dimension (sketch §3.2), lower priority.
4. Housekeeping PR: rebase `Internal_format` onto `main` (opencostid, COAR
   PURLs, `ringold`→`ringgold`, `ezb` fix) — good-faith gesture, unblocks
   1–3.
