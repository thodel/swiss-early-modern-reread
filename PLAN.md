# Medieval and Early Modern Swiss Materials (reread): Plan

Stand 18.12.2026. Fünftes Glied der Reihe nach [ssrq_print](https://github.com/thodel/ssrq_print),
[ea_print](https://github.com/thodel/ea_print), qw_print/qsg_print und
[fontes-rerum-bernensium-print](https://github.com/thodel/fontes-rerum-bernensium-print). In diesem Projekt kommen die
gedruckten **Urkundenbücher, Regestenwerke, Aktensammlungen und Chronikausgaben** des 18. bis frühen 20. Jahrhunderts
zusammen, die in diesen Editionen am häufigsten zitiert werden. Sie werden aus freien IIIF-Scans neu gelesen, als TEI
je Band aufbereitet und auf **einer** Website vorgestellt, mit einem gemeinsamen Register und Verweisen aus SSRQ, EA,
QW, QSG und FRB auf das einzelne Stück.

Der Code ist von `frb_print` abgeleitet; dort lief die Pipeline bereits einmal ganz durch (8 718 Seiten).

---

## 1. Auswahl

Die Kandidaten kamen aus dem Verweisnetz (`vernetzte-vormoderne`, `config/werke.tsv`) und wurden nach der Zahl ihrer
Zitate in SSRQ, QW, QSG und EA geordnet. Zwei Recherchen vom 18.12.2026 haben dann je Band das beste freie
Digitalisat gesucht. Aufgenommen ist ein Werk, wenn alle drei Bedingungen erfüllt sind:
1. Es gibt **IIIF** bei e-rara, MDZ (BSB) oder archive.org.
2. Das Werk ist **gemeinfrei**: Alle Bearbeiter sind vor 1956 gestorben.
3. Es gibt **keine moderne Online-Edition**.

Stand: **24 Werke, 68 Bände, 42 948 Seiten** (`config/works.tsv`, `config/sources.tsv`, `config/inventory.tsv`).
Alle Manifeste sind geholt und geprüft; ein Band (REC 3, archive.org) liefert Fehler 500.

| Welle | Werke | Bände | Seiten | Quelle |
|---|---|---:|---:|---|
| **1** (Pilot) | Regesten der Archive (Mohr; darin Einsiedeln, Kappel, Interlaken und die Berner Klöster, Rapperswil, Schanfigg, Pfäfers/Sargans, Fraubrunnen, Kreuzlingen, Disentis), Hidber, Justinger, Anshelm, Tschudi (Iselin), Steck/Tobler | 13 | 8 909 | e-rara |
| **2** | Trouillat, UB Basel 1–5, 7, 8, Herrgott, Lichnowsky, Kopp, Blumer, UB St. Gallen 1–2, REC 1, Thommen 2–4 | 27 | 18 188 | e-rara, MDZ, archive.org |
| **3** | UB Basel-Landschaft, Neugart, Strickler (Reformation), Egli, Basler Chroniken 1–7, Fürstenb. UB, Weech, Mohr CD 1, Reg. Habsb. | 28 | 15 851 | MDZ, archive.org |

**Warum Welle 1 zuerst:**
- Diese Werke werden am häufigsten zitiert (Regesten der Archive rund 980-mal unter sechs Siglen, Anshelm 713,
  Tschudi 669, Hidber 190).
- Die Vorlagen kommen von e-rara, in Bildgrösse und Gliederung so wie beim FRB.
- Die Werke sind klar gemeinfrei.
- Mit Regest, Chronik, Akten und Fraktur (Tschudi) sind alle Profile einmal dabei.

**Ausgeschlossen, mit Grund:**

| Werk | Grund |
|---|---|
| Helvetik (Strickler/Rufer, ASHR) | vom Bundesarchiv bereits digitalisiert und durchsuchbar; Bd. 12–16 bis 2040 geschützt |
| Bündner UB | frei als PDF beim Staatsarchiv GR und geschützt |
| Chartularium Sangallense | geschützt, Bd. III auf Monasterium.net |
| Wirtembergisches UB | WUB online (Landesarchiv BW) |
| Tschudi, QSG NF; UB Zug; UB Zürich 12–13; UB St. Gallen 6; Reg. Habsb. I | geschützt |
| Appenzeller UB | gemeinfrei, aber kein Digitalisat gefunden |
| Thurgauisches UB | eigene Analyse: `~/Documents/EA/UBTG_Projektanalyse.md` (nur PDFs, Bd. 4–8 geschützt) |
| UB Zürich 1–11 | gehört nicht zum Projekt (Entscheid 20.12.2026): Die Regesten sind ins Archivverzeichnis des Staatsarchivs Zürich aufgenommen und lassen sich dort anbinden, mindestens über archives-quickaccess. Für das Verweisnetz (P5) werden die UBZH-Zitate auf diese Einträge gelenkt statt auf eigene Stücke. |

**Lücken, die später zu füllen sind:**
- UB Basel 6, 9–11; Lichnowsky 4; Kopp 2; Thommen 1 und 5; Strickler 1, 3, 4; REC 2–5; UB St. Gallen 3–5; Blumer 2
  (vermutlich unvollständig).
- Beromünster (Geschichtsfreund-Beilage, e-periodica, eigener Bildweg nötig).
- Die Bandzuordnung der archive.org- und einiger MDZ-Objekte ist beim ersten Blick auf das Titelblatt zu bestätigen.

## 2. Architektur

**Ein Repo** ([`thodel/swiss-early-modern-reread`](https://github.com/thodel/swiss-early-modern-reread), öffentlich seit 30.12.2026; lokaler Ordner `~/Repos/swiss-materials-reread`) für Code, Konfiguration und Website (Pages aus `/docs`), wie beim FRB.
`smr` ist das Paket; es ist von `frb_print` abgeleitet, aber auf viele Werke ausgelegt:

| Stufe | Modul | Herkunft | Stand |
|---|---|---|---|
| 0 Inventar | `iiif`, `inventory` | frb_print, erweitert auf drei Anbieter (IIIF Presentation 2 und 3) | **fertig** |
| 1 Seiten-OCR | `ocr`, `loops` | frb_print; ein Prompt je Profil (`urkunden`, `regesten`, `chronik`, `akten`) mit Titel, Schrift und Sprachen aus `works.tsv`; gleiche Blocklabels | **gebaut, nicht gelaufen** |
| 2 Gliederung | `structure` | frb_print; bei e-rara die `structures` des Manifests (Mohr: ein Heft je Archiv), sonst aus Kolumnentiteln und Überschriften | offen |
| 3 Stücke | `segment`, `dates` | frb_print; Stück = Urkunde, Regest oder Akte mit Nummer, Datum, Regest, Überlieferung, Text; Chroniken = Kapitel | offen |
| 4 TEI | `tei` | ssrq_print/ea_print | offen |
| 5 Register | `indices` | frb_print §3a; Seite → Stück | offen |
| 6 Verknüpfung | `places`, `persons` | frb_print (Wikidata/HLS), SSRQ-Personen | offen |
| 7 Verweise | im Verweisnetz | `vernetzte-vormoderne`: neue Edition `smr`, Werke in `werke.tsv` zielen auf Stücke statt auf PDFs | offen |
| 8 Site | `site` | frb_print/ssrq_print_pages (vs-base.css) | Steck/Tobler seit 30.12.2026 in `docs/`, gebaut mit `qsg_print` (`QSG_EDITION=reread python -m qsg_print.site`), auch Stufen 2–6; für die übrigen Werke offen |

**Kennungen:**
- Stück: `<werk>-<band>-<nr>`, z. B. `hidber-1-1234`, `mohrreg-1-einsiedeln-56`. Bei Werken mit durchlaufender
  Nummer wie Hidber fällt der Band weg.
- Seite: der Canvas-Index im Manifest. Die gedruckte Seitenzahl wird aus dem Kolumnentitel gewonnen; sie ist das
  Bindeglied zu den Zitaten («Hidber II, Nr. 1234», «Anshelm IV 138»).

**Website:**
- Eine Startseite «Medieval and Early Modern Swiss Materials (reread)» mit den Werken als Kacheln.
- Je Werk eine Seite mit den Bänden und Stücken, je Stück eine Seite mit Regest, Text, Überlieferung, Scan-Link
  (IIIF-Viewer der Bibliothek) und den Verweisen aus dem Verweisnetz.
- Ein gemeinsames Personen- und Ortsregister über alle Werke.
- Rahmen und Gestaltung wie die vier bisherigen Seiten.
- Die Scans werden nicht weitergegeben; die Seite verlinkt die Bibliotheken.

## 2a. Verhältnis zum FRB-Projekt

Das FRB wird nicht hier neu gelesen. Es läuft als eigenes Projekt in `fontes-rerum-bernensium-print` weiter, in seiner
eigenen Session «Fontes Rerum Bernensium Repository». Stand dort (git, 06.12.2026):
- Alle 8 718 Seiten sind gelesen und nachgeprüft.
- 9 481 Stücke haben Anker, Seitenspannen, Datum und die Trennung von Regest und Wortlaut.
- Die Handprüfung von 50 Stücken ist vorbereitet.
- Die Ausstellungsorte sind gegen Wikidata und HLS verknüpft.
- Offen sind Personen, Register, TEI und die Website.

Daraus folgt:
- **Für `smr` ist das FRB die Vorlage.** Die Stufen 2–6 (`structure`, `segment`, `dates`, `places`) werden erst
  übernommen, wenn sie dort abgenommen sind, also nach der Handprüfung der 50 Stücke. Bis dahin baut `smr` nur Stufe
  0–1.
- **Ein Code, nicht zwei.** Was beide brauchen (IIIF, OCR-Lauf, Schleifenerkennung, Gliederung, Datum), soll später
  ein gemeinsames Paket werden. Bis dahin werden Verbesserungen von `frb_print` nach `smr` übertragen, nicht umgekehrt
  abgezweigt, und Abweichungen hier vermerkt.
- **Website:** Auf der gemeinsamen Seite erscheint das FRB als eigenes Werk, aber mit Verweis auf seine eigene
  Website und ohne Kopie der Daten. Sobald es dort Stück-JSON gibt (`out/split/<vol>.jsonl`), fliesst es in das
  gemeinsame Register ein. Ob es später ganz in die gemeinsame Seite aufgeht, entscheidet die FRB-Session nach ihrem
  Abschluss.

## 3. Phasen

| Phase | Was | Abnahme |
|---|---|---|
| **P0** Einrichten | Repo, Auswahl, Inventar, OCR-Gerüst | **erledigt 18.12.2026** (6 Tests) |
| **P1** Probe | 72 Seiten (`config/p1_sample.tsv`, je Werk 3 Seiten aus dem Rumpf des ersten Bandes) in `w1600` und nativ; Fraktur (Tschudi, Kopp) und Französisch (Trouillat) gezielt ansehen | Bildbreite, Fehlerbild je Profil, Prompt `smr-v2` |
| **P2** Gliederung | Deckel und Leerseiten aus den Manifest-`structures` (e-rara) bzw. per Bildanteil (MDZ/archive) überspringen; Registerseiten markieren | **erledigt 19.12.2026** (s. unten) |
| **P3** Vollauf Welle 1 | 8 909 Seiten über die Vorrang-Steuerung (`Yield` aus ea_print: 1 Arbeiter bei laufendem Vorrang-Job aus `config/priority.tsv`, sonst 2 am Tag, 4 nachts) | **gestartet 19.12.2026 22:08** (`scripts/run_wave.sh 1`, Log `data/wave1.log`) |
| **P4** Stücke, TEI, Site Welle 1 | Hidber und Regesten der Archive zuerst (Regestenprofil, am einfachsten zu gliedern) | 50 Stücke von Hand richtig; Site öffentlich |
| **P5** Verweisnetz | `werke.tsv` → Stückanker; SSRQ-`ref_konkordanz` → Stücke | Links aus SSRQ/QW auf Stücke |
| **P6** Wellen 2 und 3 | wie P1–P5 | |

**P1-Ergebnis `w1600` (18./19.12.2026):** 72 Seiten, 71 brauchbar, 22,6 s und 1 066 Ausgabetokens je Seite
(1 Arbeiter). Auswertung mit `scripts/p1_analysis.py`, Textauszug in `out/p1_w1600.md`.
- **Antiqua, Latein und Deutsch** (Kopp, Trouillat, Lichnowsky, Hidber, UB SG, UB BS u. a.): beim Durchlesen
  kaum Fehler; Kopfzeilen, Nummern, Daten und Archivangaben landen in den richtigen Blöcken.
- **Fraktur (Tschudi 1734):** lesbar, aber mit den typischen Verwechslungen k/f, R/K, h/S («Käten» für Räten,
  «Sarfommen» für harkommen, «Unmann» für Ammann). Die Marginalien «ANNO DOMINI» stehen im HEADER. Vor dem
  Vollauf Tschudi von Hand gegen das Bild prüfen; eventuell eigener Fraktur-Prompt oder breitere Bilder.
- **Register- und Inhaltsseiten mit Leitpunkten** können das Modell in eine Punktschleife treiben (Weech 1, S. 456,
  zweimal). Die Schleifenerkennung fängt das ab; in P2 solche Seiten markieren und mit eigenem Prompt lesen.
- **Fehler beim Bildabruf** (e-rara 503) haben den ersten Lauf abgebrochen; `trial` fängt sie jetzt je Seite ab und
  überspringt schon gelesene Seiten.
- **Labels in derselben Zeile** («[HEADER] Drittes Buch. 147»): kommen vor, der spätere Parser muss sie annehmen.
- Langsam sind die dichten Regestenwerke (Mohr Regesten 44 s, Reg. Habsb. 39 s, Tschudi 41 s): für den Vollauf mit
  rund 30 s je Seite rechnen, nicht mit den FRB-Werten.
- **Native Bildgröße (`w4000`, begrenzt auf die Scanbreite; 24 Seiten aus den 8 Werken mit Scans über 1 700 px,
  `config/p1_native.tsv`, Vergleich mit `scripts/p1_compare.py`):** kein Gewinn, deshalb bleibt **`w1600`**.
  - Antiqua (Fürstenberg, Neugart, REC, UB BS, UB SG, Weech): 0,88–0,99 gleich, die Unterschiede sind einzelne
    Wörter in beide Richtungen; nativ ist im Mittel 40 % langsamer.
  - Herrgott (Antiqua mit langem ſ): nativ liest ſ als f («profapia», «fimul»), schlechter.
  - Tschudi, am Bild von S. 1113 geprüft: beide Varianten etwa gleich falsch. Nativ trifft einzelne Buchstaben
    besser («Zweyter», «daß», «Ludwigen»), modernisiert aber («Jren» → «Ihren», «gabend» → «gaben») und lief auf
    S. 726 bis an die Tokengrenze (8 192).
  - Weech S. 456 bleibt in beiden Varianten eine Punktschleife.
- **Folgerung für Fraktur:** Die Bildgröße hilft nicht. Für Tschudi (und Steck/Tobler, Kopp Geschichtsblätter,
  falls Fraktur) braucht es einen eigenen Prompt (`smr-v2`: Schreibweise nicht modernisieren, ſ beibehalten,
  Spalten getrennt) und eine kleine Handtranskription von 3–5 Seiten, um ihn zu messen. Als Ausweg bleibt ein
  ATR-Modell für Fraktur (asteraix/UBELIX).
- **Prompt `smr-v2` und Spaltenschnitt (19.12.2026).** Messlatte: 64 Zeilen Tschudi von Hand am Scan abgeschrieben
  (`config/gold/`), Zeichenfehlerrate (CER) mit `scripts/p1_gold.py`.

  | Tschudi | w1600 v1 | w4000 v1 | w1600 v2 | c1600 v1 | **c1600 v2** |
  |---|---|---|---|---|---|
  | S. 1113 (44 Zeilen) | 3,5 % | 3,1 % | 3,5 % | 3,2 % | **2,5 %** |
  | S. 339 (20 Zeilen) | 5,3 % | 3,2 % | 4,9 % | 3,4 % | **3,6 %** |

  - `c1600`: zweispaltige Seiten am Steg schneiden, jede Spalte für sich lesen (`split_columns`; schneidet nur, wenn
    der Steg deutlich leer ist, die einspaltige Vorrede bleibt ganz). Das bringt am meisten; v2 dazu hilft auf
    S. 1113 nochmals.
  - v2 enthält: Fraktur-Verwechslungen und I/J (nur Fraktur-Werke), Beispiele zur alten Schreibweise, Randnotizen
    als ⟦m:…⟧ (nur Chroniken: auf der Registerseite Mohr CD I, S. 361 trieb diese Regel das Modell
    reproduzierbar in eine Zahlenschleife), Punktreihen höchstens drei Punkte.
  - Verworfen: «ſ nie als f» liess Mohr CD (Antiqua mit langem ſ) gerade ſ als f lesen («difem», «probft»).
  - Kopp (Fraktur 1835, einspaltig), gemessen 20.12.2026 an 42 von Hand abgeschriebenen Zeilen (S. 95 und 157,
    `config/gold/KOPP_1_*`, Entwurf zur Prüfung): v1 1,4 % / 0,7 %, v2 2,3 % / 0,4 % CER. Kein Gewinn durch v2;
    Kopp und die übrige Fraktur des 19. Jahrhunderts bleiben bei v1.
  - Weech I, S. 456 (Siegelumschrift mit Punktreihen) bricht in allen Varianten in eine Punktschleife; solche
    Seiten kommen auf eine Liste für Handkorrektur, der Vollauf versucht sie einmal mit Temperatur 0,3.
- **Entscheid für den Vollauf:** Tschudi mit `c1600` und `smr-v2`; alle anderen Werke `w1600` mit `smr-v1`
  (für Kopp am 20.12.2026 bestätigt). Zeitbedarf `c1600`:
  zwei Aufrufe je Seite, 58 s statt 41 s (Mittel der 3 Tschudi-Seiten).

**P2-Ergebnis (19.12.2026):**
- **e-rara** (15 Bände): `python -m smr.pagemap build` liest die `structures` der Manifeste; jede Seite bekommt das
  Label des kleinsten Abschnitts, der sie enthält. `config/page_map.tsv`: 1 422 Seiten mit Rolle, davon 140 Deckel
  (Vorderdeckel/Rückdeckel mit Spiegel und Vorsatz), 76 Titel, 150 Inhalt, 299 Vorwort/Einleitung, 757 Register.
  `pagemap apply` setzt die Deckel in `pages.db` auf `skip`. Stichprobe am Bild: Deckel, Vorsätze, Leerblätter;
  Tschudis Frontispiz liegt nicht im Deckelabschnitt und wird gelesen.
- **MDZ und archive.org** (53 Bände, 28 795 Seiten): keine `structures`, nur laufende Nummern als Seitenlabel.
  Stattdessen prüft der Vollauf jedes Bild vor dem Modellaufruf: `ink_score` (Anteil starker Kanten, 200 px breit,
  Ränder weg). Unter 0,002 → Status `blank`, kein Modellaufruf, kein zusätzlicher Download. Gemessen: Leerseiten und
  Deckel ≤ 0,0007, Textseiten ≥ 0,04 (alle 72 Stichprobenseiten darüber). Dazwischen (0,002–0,015) liegen
  Bibliotheksschilder, Stempel und Signaturen; sie werden gelesen, ebenso marmorierte Deckel (0,04) und die
  Google-Hinweisseite der archive.org-Scans: diese drei erkennt erst der Text.
- **Register** in MDZ- und archive.org-Bänden werden nach dem Lesen markiert: Seiten mit überwiegend `[INDEX]`-
  Blöcken. Register werden gelesen (Personen und Orte für das gemeinsame Register), aber nicht in Stücke zerlegt.
- Der Vollauf nimmt Variante und Prompt je Werk aus `RUN_SETTINGS` (P1-Entscheid: Tschudi `c1600` + `smr-v2`,
  sonst `w1600` + `smr-v1`).

**Hidber und Justinger neu gelesen (30.12.2026):** alle 2117 Seiten mit Claude Sonnet 5.6 (`scripts/read_claude.py`, `prompts/hidber_v1.md`,
`prompts/chronik_v1.md`), übernommen mit `python -m smr.adopt`; die qwen-Lesung bleibt in der Tabelle `replaced`. `scripts/compare_readings.py`: Hidber
2 % der Wörter anders, keine Lücken im Text; Justinger 2,7 %, die alte Lesung liess an 37 Stellen 1169 Wörter aus. Danach `smr.pieces build` (2874 Stücke, keines
ohne Archivnachweis oder Drucke, vorher 44) und in qsg_print `scripts/smr_db.py`: Website unter `docs/v/HIDBER_1`, `HIDBER_2`, `JUSTINGER`. Der Entwurf unten beschreibt den Stand davor.

**Anshelm (31.12.2026):** alle sechs Bände mit Claude Opus 5.6 gelesen und in Kapitel und Jahre geteilt, `docs/v/ANSHELM_1` bis `ANSHELM_6`; Zahlen und offene Punkte in `ANSHELM.md`.

**P4-Entwurf Hidber (21.12.2026, `smr/pieces.py`, `python -m smr.pieces build --work hidber`):** Stücke nach dem
Muster von `frb_print.structure`/`segment` (Nummern als Kandidaten, die die Zählung fortsetzen müssen; Datumsparser aus
`frb_print.dates` kopiert, Monatskürzel ergänzt). Ergebnis `out/pieces/hidber.jsonl`:
- **alle 2 874 Stücke** (Nr. 1–2814 über beide Bände, Hidber endet 1200, dazu die Nachträge 2815–2874, siehe unten),
  keine Nummer fehlt; 3 Nummern erschlossen
  (2248, im Druck «2448.»; 1499, gelesen «1599.»; 2454, oben auf der Seite nicht gelesen), 59 Kandidaten verworfen
  (Kolumnentitel-Jahre).
- Datum und Regest bei allen 2 874 gelesen; Archiv und Drucke abgetrennt bei allen bis auf 44 (dort hängen die
  Drucknachweise ohne Trennstrich am Regest, meist lange Literaturlisten). Kein Stück springt mehr im Jahr zurück.
  7 Stücke laufen über vier bis sechs Seiten; geprüft: echte lange Stücke (Papst- und Kaiserprivilegien), keine
  übergangene Nummer.
- Handkorrekturen am Bild in `config/pieces_hand.tsv` (der Text bleibt, wie gelesen; korrigiert wird das ausgewertete
  Datum, Feld `hand` mit Art und Begründung): Druckfehler 1828 «1045?» (1145), 2303 «1173—1120.» (1173—1200),
  Nummer 2248 gedruckt «2448.»; Lesefehler 119 «789.» (780).
- Lesemuster, die der Zerleger auffängt: Nummer ohne Punkt («438», «1106:»); Nummer allein als DATE gelabelt;
  Nummer im Kolumnentitel, wenn das Stück oben auf der Seite beginnt («114 / 859. / 576.»); zu hoch verlesene
  Nummer vor ihrer Folge («1324.» vor 1322, 1323 wird 1321); Jahr als `⟦nr:726⟧` oder `⟦nr:1106?⟧` (der Prompt
  `smr-v1` verlangt die Stücknummer an dieser Stelle); Nummer und Datum in einer Zeile («386. 830. Febr. 27.»);
  Jahresbereich mit Strich («996—1017.», «720 - 737.»); Datum in Klammern als erschlossen («(811. Sept. 19.)»);
  Gedankenstrich als « - » oder fehlend («1093? Witbert …»); Regest ohne Strich nach der Datumsformel
  («835. Febr. 14. Erzbischof …»); Archivzeile als NOTES gelabelt, mit Abkürzungen im Archivnamen («Cur, bischöfl.
  Arch.») oder ganz ohne Archiv («—. Cod. Tradd. 239.»).
- Stichproben am Bild (S. 48 Nr. 257–259; S. 336 Nr. 1320–1322; II S. 221 Nr. 2247–2250): Nummern und Felder stimmen;
  Lesefehler der OCR («Gundbirce», «weiteren» für «weitern») bleiben.
- **Abgleich mit der Konkordanztabelle in Hidber II** (S. LXXV–LXXXIV, 26.12.2026): `config/hidber_konkordanz.tsv`
  (960 Zeilen, Hidber = Wartmann = Neugart, alle zehn Seiten am Bild geprüft), `python -m smr.concordance` schreibt
  `out/hidber_konkordanz.md`; die Nummern stehen in den Stücken als Feld `concordance` (953 Stücke).
  - Wartmann: 787 Stücke zitieren ihn und haben eine Nummer in der Tabelle; 61 erhalten die Nummer nur durch die
    Tabelle (Bd. 2 und 3 waren beim Druck des Registers noch nicht da); 3 zitieren ihn ohne Nummer in der Tabelle
    (587, 742, 843). Neugart: 723, 17 und 15.
  - Die Seitenangaben der Stücke steigen mit den Nummern der Tabelle; von den 22 gemeldeten Ausreissern sind 20 am
    Bild angesehen (nicht 951 und 959, die nur neben falschen Seiten stehen): alle richtig gelesen; wo die Seite nicht
    passt, steht sie so in Hidber («Neugart 1, 390» bei 580 zwischen S. 308 und 310).
  - Druckfehler der Tabelle (Spalte `note`, Nummern bleiben wie gedruckt): «233» für 333; Wartmann bei 831 und 901,
    Neugart bei 582 und 1025 doppelt vergeben. 293/454 und 352/514 sind je dieselbe Urkunde unter zwei Daten.
- **Nachträge in Bd. II** (Seiten 722–748, 26.12.2026): 60 Stücke, Nr. 2815–2874, 708–1223. Sie waren über den Titel
  («… Urkundenregisters») als Register eingestuft; `smr.pagemap` nimmt sie jetzt aus. Gedruckt sind zwei Nummern
  («2816 oder 7a»); `nr` ist die laufende, `place_nr` der Platz in der Hauptreihe. Vier Seiten am Bild geprüft (483, 493,
  495, 505). Rest: bei 2870 steht der Ort des Archivs («Münster (im Kt.») noch im Regest, die OCR teilt dort falsch.
- Dabei auch im Hauptteil berichtigt: Archivzeilen mit «-», «—.» oder Strich am Anfang oder Ende (vorher stand der Druck
  im Feld `archive`), Datierungsformeln über einen Blockwechsel, Striche in Klammern, Tagesspannen («März 9. — Juni 1.»),
  doppelt gelesene Jahre («781. 781. Mai 13.»).
- Offen: die 44 Stücke mit Drucknachweisen im Regest; Personen und Orte (wie FRB,
  sobald dort abgenommen).

**Aufwand nach den FRB-Werten** (80–270 Seiten je Stunde mit 2 Arbeitern, rund 1 100 Ausgabetokens je Seite):
- Welle 1: 8 909 Seiten, 2–4 Tage Lauf.
- Alle drei Wellen: 42 948 Seiten, 2–3 Wochen Lauf in Abschnitten.
- Die Läufe gehen immer hinter SSRQ, Telefonbüchern und Vernetzter Schweiz (`ea-gpu-priority`).

## 4. Risiken

- **Fraktur** (Tschudi 1734, Kopp 1835, vermutlich Lichnowsky): qwen3.8 hat Fraktur bisher nur in der EA gesehen.
  P1 entscheidet, ob ein eigener Prompt oder ein anderes Modell nötig ist.
- **Bildqualität der MDZ-Scans** (oft 1 500 px breit, Google-Scans): eher EA-Lage als FRB-Lage.
- **Sammelbände ohne Gliederung:** Trouillat kommt mit 4 700 Seiten in einem Manifest, Steck/Tobler in einem. Die
  Bandgrenzen müssen aus den Titelblättern kommen.
- **Gleiche Stücke in mehreren Werken:** Hidber verweist auf die Drucke, Mohrs Regesten teilen Stücke mit dem UB
  St. Gallen. Das ist eine Chance für Konkordanzen, aber Ursache von Doppeltreffern im Register.
- **Rechte:** REC 1 (Ladewig †1940; Mitbearbeiter Müller unklar) und Reg. Habsb. II/1 (Bearbeiter unklar) stehen
  auf `prüfen`, bis die Todesjahre feststehen.
- **e-rara-Last:** höfliche Anfragen; Bilder werden einmal geholt und zwischengespeichert.

## 5. Offene Entscheide

1. ~~Repo-Name und Sichtbarkeit~~: entschieden 20.12.2026, `thodel/swiss-early-modern-reread`, zuerst privat, inzwischen öffentlich.
2. ~~Reihenfolge innerhalb von Welle 1~~: der Vollauf geht nach Band (Alphabet), Welle 1 läuft seit 19.12.2026.
3. ~~Gehört das UB Zürich hierher?~~ Nein, entschieden 20.12.2026: die Regesten stehen im Archivverzeichnis des Staatsarchivs Zürich und werden dort angebunden (mindestens über archives-quickaccess).

## 6. Befehle

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/python -m smr.inventory              # Manifeste holen → config/inventory.tsv
.venv/bin/python -m smr.ocr init               # Seiten in data/pages.db registrieren
.venv/bin/python -m smr.ocr sample             # P1-Stichprobe
set -a && . ~/.gpustack.env && set +a
.venv/bin/python -m smr.ocr trial --variant w1600   # P1 (nur mit Freigabe, GPU-Vorrang beachten)
```
