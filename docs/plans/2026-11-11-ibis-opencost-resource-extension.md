# IBIS-Erweiterung des openCost-Schemas: `resource` für die Informationsversorgung (Modul 1)

Datum: 2026-11-11
Status: Diskussionsentwurf (Grundlage für Fachabstimmung)
Bezugsdokumente:

- Gap-Analyse: `docs/plans/2026-11-04-opencost-modules-1-4-gap-analysis.md`
- Modulares Referenzmodell: Meistring et al. 2025, doi:10.5281/zenodo.13828013
- Projektantrag IBIS (AP 2, AP 3.2)
- openCost: <https://github.com/opencost-de/opencost>

---

## 1. Ausgangslage

IBIS aggregiert Kostendaten entlang des modularen Referenzmodells und kommuniziert
über das openCost-Metadatenschema. Das openCost-Format modelliert jedoch
ausschließlich zwei Entities:

| Entity | Inhalt | Identifier-Zwang |
|---|---|---|
| `publication` | DOI-identifizierter Artikel + Invoices, 12 Publikationskostentypen | DOI |
| `contract` | Transformative Agreements (ESAC/opencostid), `invoice_group` mit Zeiträumen, Kostenarten publish / read / publish and read / service fee / vat | ESAC/opencostid |

Der Abgleich mit dem Referenzmodell (siehe Gap-Analyse) zeigt:

| Modul | Blatt-Elemente | openCost (main) | openCost (Internal_format) |
|---|---|---|---|
| 1 – Informationsversorgung | ~29 | **1/29** (Read-Komponente P&R) | 1/29 |
| 2 – Publikationsproduktion | ~19 | 11/19 (CODA-Fall) | 11/19 + Erweiterungen |
| 4 – Infrastrukturen & Betrieb | ~27 | **0/27** | 0/27 |

**Kernbefund:** Erwerbungsdaten (Modul 1) sind ressourcen- und positionenbezogen
(Zeitschriften, Bücher, Datenbanken, Lieferanten, Lizenzzeiträume, lokal vs.
konsortial, Bezugsmechanismen). openCost kennt keine dieser Strukturen —
Erwerbung ist nicht „unvollständig abgedeckt", sondern strukturell außerhalb des
Schemas. Dieselbe Lücke betrifft Modul 4 (Asset- statt Publikationssicht).

Die Read-Komponente von Publish-and-Read-Verträgen bleibt bewusst im bestehenden
`contract` (der einzige direkt abgedeckte Fall); Titel-level-Zuordnung kann später
über einen `part_of_contract`-Zeiger ergänzt werden.

## 2. Vorschlag: additive `resource`-Erweiterung

Neuer Entity-Typ `resource` im openCost-Erweiterungsstil (analog
`opencost_types_intern.xsd`): neues Element als zusätzlicher Member der
`data_type`-`xs:choice`, gleiche Konventionen (`non_empty_string`, `date_format`,
`currency`), gleiche Root-/ID-/Datums-Muster.

### 2.1 Dimensionales statt flaches Modell

Die ~29 Blatt-Elemente des Referenzmodells sind kein flaches Vokabular, sondern
ein **Kreuzprodukt aus vier Dimensionen**. Diese werden als eigene Felder
modelliert; die Blätter ergeben sich für das Reporting automatisch:

| Dimension | Werte | Referenzmodell-Beispiele |
|---|---|---|
| `resource_type` | book, journal, database, aggregator, av-medium, newspaper, loose-leaf, microform, consumable, service, other | „Bücher", „Datenbanken", „Zeitschriften (nur lesen)", „Sonstige Medien" |
| `medium` | **print**, electronic, print and electronic, other | „Einzelkauf (print)" vs. „Einzelkauf (elektronisch)" |
| `scope` | local, consortial *(nur bei Lizenzierung)* | „lokal oder konsortial" |
| `cost_type` | one-off purchase, single license, package purchase, package license, subscription, pay-per-view, pledge, personal license, service fee, lump sum, other | „Einzelkauf", „Paketlizenzierung", „Pay-per-View", „Pledging", „Subskriptionsverträge" |

Beispiel: „Paketlizenzierung (elektronisch, konsortial)" =
`resource_type=journal`, `medium=electronic`, `scope=consortial`,
`cost_type=package license`.

Vorteile gegenüber einem 29er-Enum:

- Reporting entlang des Referenzmodells entsteht aus dem Kreuzprodukt, ohne dass
  jede Kombination im Schema gepflegt werden muss.
- Neue Mechanismen (z. B. Subscribe to Open als `pledge`-Spezialfall) sind ein
  Enum-Wert statt einer Strukturänderung.
- Die Vokabular-Pflege bleibt beim Referenzmodell/der Community, nicht im XSD.

### 2.2 XSD-Skizze (Entwurf, erweitert um `medium`)

Namenswahl: `cost_type` entspricht der openCost-Konvention, dass jede Entity
ihr eigenes Cost-Type-Vokabular trägt (`publication` → 12 Typen, `contract`
→ publish / read / publish and read / service fee / vat). `resource` erhält
dementsprechend `resource_cost_type` als drittes Entity-Vokabular — gleiche
Elementstruktur (`cost_type` / `currency` / `amount` / `vat`), dadurch
wiederverwendbare Validierungs- und Reader-Logik.

```xml
<xs:complexType name="resource_type">
  <xs:all>
    <xs:element name="resource_name" type="non_empty_string" />
    <xs:element name="resource_identifiers" type="resource_identifiers_type"
                minOccurs="0" />  <!-- ezb / ISSN / ISBN / lokale ID -->
    <xs:element name="resource_type" type="resource_classification" />
    <xs:element name="medium" type="resource_medium" />       <!-- print | electronic -->
    <xs:element name="scope" type="resource_scope" minOccurs="0" /> <!-- local | consortial -->
    <xs:element name="vendor" type="non_empty_string" minOccurs="0" />
    <xs:element name="institution" type="institution_type" />
    <xs:element name="cost_data" type="resource_cost_data_type" />
  </xs:all>
</xs:complexType>

<!-- Kostentruktur wortgleich aus dem `contract`-Teil des openCost-Schemas
     übernommen (invoice_group / invoices_period / invoice / amounts_paid /
     amount_paid). Einziger Unterschied: das Vokabular `resource_cost_type`.
     Vorteile: FOLIO-Rechnungen mappen 1:1 (invoice = Rechnung,
     amount_paid = Rechnungsposition), Subskriptions-/Lizenzzeiträume sind
     abgedeckt (mehrere invoice_groups möglich), Validierungs- und
     Reader-Logik wird mit openCost geteilt. -->
<xs:complexType name="resource_cost_data_type">
  <xs:sequence>
    <xs:element name="invoice_group" maxOccurs="unbounded">
      <xs:complexType>
        <xs:all>
          <xs:element name="group_id" type="non_empty_string" />
          <xs:element name="invoices_period">
            <xs:complexType>
              <xs:all>
                <xs:element name="from" type="date_format" />
                <xs:element name="to" type="date_format" />
              </xs:all>
            </xs:complexType>
          </xs:element>
          <xs:element name="invoice" maxOccurs="unbounded">
            <xs:complexType>
              <xs:all>
                <xs:element name="amount_invoice" minOccurs="0">
                  <xs:complexType>
                    <xs:all>
                      <xs:element name="currency" type="currency" />
                      <xs:element name="amount" type="xs:decimal" />
                    </xs:all>
                  </xs:complexType>
                </xs:element>
                <xs:element name="invoice_number" type="non_empty_string" minOccurs="0" />
                <xs:element name="creditor" type="non_empty_string" minOccurs="0" />
                <xs:element name="dates" type="dates_type" />
                <xs:element name="amounts_paid">
                  <xs:complexType>
                    <xs:sequence>
                      <xs:element name="amount_paid" maxOccurs="unbounded">
                        <xs:complexType>
                          <xs:all>
                            <xs:element name="currency" type="currency" />
                            <xs:element name="amount" type="xs:decimal" />
                            <xs:element name="cost_type" type="resource_cost_type" />
                            <xs:element name="vat" type="xs:decimal" minOccurs="0" />
                          </xs:all>
                        </xs:complexType>
                      </xs:element>
                    </xs:sequence>
                  </xs:complexType>
                </xs:element>
              </xs:all>
            </xs:complexType>
          </xs:element>
        </xs:all>
      </xs:complexType>
    </xs:element>
  </xs:sequence>
</xs:complexType>

<xs:simpleType name="resource_medium">
  <xs:enumeration value="print" />
  <xs:enumeration value="electronic" />
</xs:simpleType>

<xs:simpleType name="resource_cost_type">
  <!-- spiegelt die Mechanismen des Referenzmodells, nicht dessen 29 Blätter -->
  <xs:enumeration value="one-off purchase" />
  <xs:enumeration value="single license" />
  <xs:enumeration value="package purchase" />
  <xs:enumeration value="package license" />
  <xs:enumeration value="subscription" />
  <xs:enumeration value="pay-per-view" />
  <xs:enumeration value="pledge" />
  <xs:enumeration value="personal license" />
  <xs:enumeration value="service fee" />   <!-- Fernleihe / Dokumentlieferung -->
  <xs:enumeration value="lump sum" />
  <xs:enumeration value="other" />
</xs:simpleType>
```

Anmerkungen:

- `medium` ist Pflichtfeld und trägt die Print/elektronisch-Unterscheidung des
  Referenzmodells explizit (in der früheren Skizze fehlte diese Dimension).
  Seit 2026-11-20 vier Werte: `print`, `electronic`, `print and electronic`
  (FOLIO `orderFormat = "P/E Mix"`) und `other` (Dienste/sonstige Erwerbungen
  ohne Trägerform; die Referenzmodell-Unterscheidung entfällt dort, *„In diesen
  Erwerbungsattributen wird nicht nach print oder elektronisch unterschieden"*).
  Die Erweiterung ist additiv; bestehende Dokumente bleiben gültig.
- **Reservierte Kosten (Commitments):** optionale `amounts_reserved` als
  Geschwister von `cost_data`, gleiche Form wie `amounts_paid`, **ohne `vat`**:
  Encumbrances sind Budgetbindungen vor der Rechnung und tragen keine
  Steueraufteilung; FOLIO modelliert außerdem nicht, ob der Betrag netto oder
  brutto ist. Ein `vat`-Feld würde fälschlich die openCost-Netto-Semantik von
  `amount` behaupten. Die MwSt. entsteht mit der Rechnung und gehört zu
  `amounts_paid`; beim Zahlen wird die Reservierung released.
  Optionales `fiscal_year` (Code, z. B. `FY2026`) hält das Budgetjahr fest —
  Reservierungen sind je Geschäftsjahr, und ohne das Feld wären mehrere
  Encumbrances einer Ressource nicht mehr pro Jahr zuordenbar.
  Semantik: `amount` = aktuell noch gebundene Summe der `Unreleased`
  Encumbrances, **nicht** `initialAmountEncumbered` (das überzeichnet nach
  Teilzahlungen). Getrennt von `amounts_paid` halten; Reports dürfen beide
  Sichten nicht blind addieren. Beleg: FOLIO-Encumbrances, live geprüft
  2026-11-20 (6 Unreleased = 200 USD, 2 Released = aktuell 0 / initial
  1803,37 USD). Währung ist die Fund-/Ledger-Währung, nicht die
  Rechnungswährung.
- Pauschalen sind `cost_type=lump sum` ohne Ressourcenbezug
  (`resource_name` z. B. „Pauschale Informationsversorgung 2026").
- Semantik der Beträge folgt exakt openCost: `amount` = **Netto** in der
  genannten Währung, `vat` = **Mehrwertsteuerbetrag in derselben Währung**
  (nicht Prozent); bei nicht differenzierbarer MwSt. separate
  `amount_paid`-Position mit `cost_type=vat` möglich. `amount_invoice` ist
  der Bruttogesamtbetrag laut Rechnung.
- **Warum `invoices_period`, wo `publication` sie nicht hat:** Publikationskosten
  sind punktuell (eine Rechnung, kein Zeitraum) — Erwerbung umfasst auch
  **wiederkehrende** Kosten (Subskriptionen, Paketlizenzen, Datenbanken) mit
  Rechnungsdaten, die vom Lizenzzeitraum abweichen. Für Einzelerwerb ist die
  Struktur degeneriert (eine `invoice_group`, Zeitraum = Erwerbungsdatum) —
  kein Extra-Codepfad für „punktuell vs. periodisch".
- Pay-per-View-Mengen: openCosts `amount_paid` kennt kein `quantity`-Element;
  entweder pro Abrechnungseinheit eine Position oder später ein
  additives `quantity`-Element vorschlagen. **Offen.**

### 2.3 Vokabular-Abgleich: bewusst kein COAR-Crosswalk für `resource_type`

**Entscheidung:** `resource_type` bekommt keinen Crosswalk zu den COAR resource
types. Begründung:

- COAR (Vokabular 3.2, 2024) klassifiziert das **Genre wissenschaftlicher
  Outputs** („genre of a resource … deposited in repositories or published in
  ejournals"); unser `resource_type` klassifiziert **Erwerbungsgegenstände /
  Medienklassen** (Referenzmodell-Perspektive). Die Wortgleichheit bei
  `book`/`journal` ist zufällig, nicht semantisch — ein `skos:closeMatch`
  würde eine Äquivalenz behaupten, die nicht besteht.
- Deckung wäre ohnehin klein (~3 von ~11 Werten); Datenbanken, Aggregator-
  Pakete, Loseblattwerke, Mikroformen und Verbrauchsliteratur haben keine
  COAR-Entsprechung. Für Modul 4 (`infrastructure`, z. B. Hardware) gilt das
  erst recht.
- Die übergreifende Verbindung zwischen den Modulen läuft über
  **Identifikatoren, nicht über Typ-Mappings**: dieselbe Zeitschrift in
  Modul 1 (Subscription) und Modul 2 (APC auf einen Artikel daraus) wird über
  ISSN bzw. DOI verknüpft — dafür sind `resource_identifiers` (Modul 1) und
  der DOI (Modul 2, openCost-Standard) da. COAR bleibt unangetastet für das,
  wofür es gebaut ist: `publication_type` in openCost (Modul 2 / CODA).

Semantisch ehrliche Mapping-Anker — dort, wo beide Seiten tatsächlich dasselbe
beschreiben (Beschaffungsart bzw. Trägerform) — bleiben dokumentiert:

| Standard | Semantisch passend für |
|---|---|
| MARC 21 „Method of acquisition" (Holdings 008/07) | `scope=consortial` ↔ `c` („cooperative or consortial purchase"); sonst Geschäftsrichtung (purchase, lease, membership, exchange, gift) — ohne Lizenz-Granularität, ohne `subscription` |
| RDA media/carrier types | `medium` ↔ `unmediated volume` (print) / `online resource` (electronic); Mikroformen ↔ `microform` |
| DCMI Type / ONIX ProductForm | zu grob bzw. verlagszentriert; kein direkter Nutzen |

Ein eigenes Erwerbungs-Kosten-Vokabular existiert daneben nicht; das
Referenzmodell ist faktisch der beste verfügbare Anker für `resource_type` und
`cost_type`.

Falls die Community später doch Mapping-Bedarf äußert, ist SKOS (W3C, RDF) das
Austauschformat dafür (`skos:closeMatch`/`exactMatch`) — der Aufwand wird aber
bewusst erst bei nachgewiesenem Bedarf getätigt.

### 2.4 Namespace-Entscheidung

Das `ib:`-Präfix ist rein kosmetisch; wirksam ist der targetNamespace.
**Empfehlung:** gleicher targetNamespace (`https://opencost.de`) und additive
Erweiterung im Stil von `opencost_types_intern.xsd`.

- openCost-Tooling (Validierung, Reader, z. B. der IBIS-Importer) bleibt kompatibel.
- Der Antrag sieht vor, abgedeckte Bedarfe später an die openCost-Community
  zurückzugeben — das setzt voraus, dass die Erweiterung von Anfang an im
  openCost-Stil gebaut ist. Ein eigener Namespace müsste später migriert werden.

## 3. FOLIO-Mapping (AP 3.2)

Welche Dimensionen lassen sich aus FOLIO ableiten, welche brauchen
institutionelle Konventionen?

| Schema-Feld | Quelle in FOLIO | Status |
|---|---|---|
| Kosten (amounts, currency, vat) | Finance transactions (encumbrance / payment), Invoices | direkt ableitbar |
| Lizenz-/Bezugszeitraum | Order (ongoing) bzw. Invoice-Perioden | direkt ableitbar |
| `vendor` | Organization | direkt ableitbar |
| `medium` | PO-Line-Format (physical / electronic / P/E mix / other) | direkt ableitbar (`P/E Mix` → `print and electronic`, `Other` → `other`) |
| `resource_name`, Identifikatoren | PO-Line-Titel, Instance (ISBN/ISSN) | größtenteils ableitbar |
| `resource_type` | nicht nativ → Konvention (Material type / Tags) | institutionell zu vereinbaren |
| `cost_type` | teils ableitbar: Order type *Ongoing* → subscription / package license; *One-time* → purchase; PpV / Pledging / S2O nicht nativ | Konvention nötig |
| `scope` | nicht nativ → Tags / Notiz-Konvention | institutionell zu vereinbaren |

Konsequenz: Das Schema trägt die ableitbaren Felder sauber; für die übrigen
definieren wir ein kleines Regelwerk (z. B. FOLIO-Tags oder Expense classes als
Träger der Mechanismus-/Scope-Klassifikation). Genau dieser Punkt ist auch der
wertvollste Community-Feedback-Beitrag an openCost (der Antrag sieht ein solches
Feedback ausdrücklich vor).

## 4. Offene Punkte für die Abstimmung

1. ~~**`medium` bei Fernleihe/sonstigen Diensten:** dritter Enum-Wert `n/a` oder
   Feld optional lassen?~~ **Entschieden 2026-11-20:** `other` (Pflichtfeld
   bleibt); zusätzlich `print and electronic` für P/E-Mix.
2. **Mechanismus-Klassifikation in FOLIO:** Tags, Expense classes oder
   Order-type-Kombination als Träger? (Wirkt sich auf Plugin-Design aus.)
3. **S2O / Pledging:** eigenes `cost_type=pledge` mit Journal-Bezug —
   ausreichend gegenüber dem Referenzmodell, oder braucht S2O eine eigene
   Kennzeichnung?
4. **Identifikatoren:** Minimum-Set festlegen (ISSN/ISBN, ezb-ID, lokale ID?) —
   relevant für Zusammenführung mit CODA/E-Media-Daten (Modul-übergreifende
   Verknüpfung läuft über Identifikatoren, nicht über Typ-Mappings).
5. **Pauschalen ohne Ressourcenbezug:** eigenes Mini-Element oder `resource`
   mit Platzhalternamen?
6. **Zeitplan der Community-Koordination:** Konzeptpapier an openCost — wann?
   (Empfehlung aus der Gap-Analyse: erst IBIS-intern erproben, dann upstream.)

## 5. Nächste Schritte

1. ✅ XSD finalisiert: `docs/xsd/opencost_ibis.xsd` (IBIS-Erweiterung, inkludiert
   die unveränderten offiziellen `opencost.xsd`/`opencost_types.xsd` aus dem
   openCost-Repo, Stand 2026-11-11). Erlaubt gemischte Dokumente
   (`publication` + `contract` + `resource` in einer Datei).
2. ✅ Beispiel validiert: `docs/examples/resource-example.xml` — schema-gültig;
   Negativfälle (falsche Enums, fehlendes `medium`) und gemischtes Dokument
   per Testlauf gegen die XSD geprüft.
3. Django-Modell `Resource` (nach dem `open_cost.py`-Muster) + Reader/Importer.
4. API-Anbindung FOLIO → IBIS so bauen, dass sie direkt in diese Struktur mündet.
