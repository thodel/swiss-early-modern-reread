# Berner Chronik (Valerius Anshelm): Probe und Plan

Stand 31.12.2026: alle sechs Bände mit Opus 5.6 gelesen, gegliedert und auf der Website, ohne das Wörterverzeichnis (Bd. 6, S. 335–374). Es fehlen die Verknüpfung und die Klärung der Rechte am Wörterverzeichnis. Ausgabe: *Die Berner-Chronik des Valerius Anshelm*, hg. vom Historischen Verein des Kantons Bern, 6 Bände, Bern 1884–1901 (e-rara 31067038–31067043), 2788 Bilder.

## Lesung (31.12.2026)

2744 Seiten, rund 894 000 Wörter; 25 Seiten sind leer. Keine Seite fehlt oder bricht ab. Listenpreis mit Probe und Nachlesungen 170 USD, die Wochenanzeige stieg heute von 49 auf 52 %.

- **Prüfung** (`scripts/check_reading.py`): Gegen die alte Lesung fehlt nichts Gedrucktes; was nur die alte hatte, waren Zeilenzahlen, eine Bleistiftnotiz, Durchscheinendes und Endlosschleifen. Neu hinzugekommen sind die vier nie gelesenen Seiten und mehrere ausgelassene Stellen.
- **Zirkumflex:** `prompts/anshelm_v1.md` behauptete, â und ô kämen nicht vor. Der Druck hat sie («ân» = ohne; oft im Wörterverzeichnis Bd. 6). Wörterverzeichnis und verdächtige Seiten sind mit `prompts/anshelm_v2.md` neu gelesen; einzelne seltene Fälle können noch als aͤ oder oͤ dastehen. Für weitere Lesungen v2 verwenden.
- **uͤ und ů** bleiben die unsicherste Stelle: Zwei Lesungen derselben 42 Seiten weichen bei 10 von rund 13 000 Wörtern ab. Im Kleindruck des Wörterverzeichnisses ist das Zeichen bei 1600 Pixeln oft nicht zu entscheiden.

## Gliederung (31.12.2026)

2196 Stücke: 2189 Kapitel und Jahrestitel, 7 Abschnitte der Einleitungen. Code in qsg_print (`config/pieces.json`, `qsg_print/records.py`, Zweig `hidber-justinger`).

- **Kapitel** sind die fetten Überschriften. Gesperrte und kursive Zwischentitel (109, etwa die Artikel des Stanser Verkommnisses) bleiben im Kapitel. Fett oder nicht ist am Bild gemessen (`scripts/heading_weight.py`: Breite der Striche gegen den Text der Seite, fett um 1,5, sonst um 1,0); die Grenzfälle sind angesehen, die Liste steht in qsg_print `config/subheads.tsv`.
- **Jahre** kommen von den Jahrestiteln: 1474 bis 1536 vollständig, 1475/76 im Druck gemeinsam; 1533 hat keinen Titel. Der Jetzerhandel (1508/09) steht im Druck unter 1507, dort gilt der Kolumnentitel. Die Kapitel vor 1474 sind nur zum Teil und unsicher datiert.
- **Geprüft:** 50 zufällige Kapitelanfänge am Bild, alle richtig. Keine fette Zeile steht im gewöhnlichen Text (Messung über 2564 Seiten).
- **Anmerkungen:** 6128; 43 ohne auffindbares Zeichen im TEI. Zeichen in den Überschriften stehen neben dem Titel (`title_notes`).
- **Register** (Bd. 6): 5000 Einträge, davon 1225 Untereinträge, und 2572 Wörter; 26 401 Verweise, 7 ohne Kapitel (Zahlen über das Bandende hinaus oder Seiten ohne Kapitel). In 77 % (Register) und 83 % (Wörter) steht das Stichwort in dieser Schreibung auf der Seite.
- **TEI** gültig, 0 tote Links.

## Ergebnis der Probe

100 Seiten aus allen sechs Bänden (`config/anshelm_sample.tsv`), gelesen mit demselben Prompt (`prompts/anshelm_v1.md`), rund 31 600 Wörter.

| | Opus 5.6, «low» | Sonnet 5.6, «medium» | Sonnet 5.6, «low» |
|---|---|---|---|
| Abweichung von Opus: Zeichen über Vokalen | – | 217 Wörter (0,7 %) | 792 Wörter (2,5 %) |
| Abweichung von Opus: Buchstaben, Ziffern, Anmerkungszeichen | – | 27 (0,09 %) | 18 (0,06 %) |
| ausgelassener Text | – | keiner | eine Seite fast ganz (266 Wörter, Bild 5009) |
| Listenpreis je Seite | 0,060 USD | rund 0,034 USD | 0,030 USD |

- **Der Wortlaut ist bei Opus und Sonnet fast gleich.** Der Unterschied liegt bei den kleinen Buchstaben über den Vokalen: Der Druck trennt aͤ, oͤ, uͤ (kleines e) von ů (kleines o).
- **Am Bild beurteilt:** 24 zufällig gezogene Unterschiede bei diesen Zeichen (Opus gegen Sonnet «medium», aus den ersten 87 Seiten). 22 waren im Ausschnitt zu sehen: Opus hat 21-mal recht, Sonnet einmal («frîheiten», Bild 5208). Wo beide gleich lesen, war in einer Stichprobe von 40 Wörtern kein Fehler zu sehen (rund 25 davon lagen im Ausschnitt).
- Der gemessene Preis von Sonnet «medium» (0,020 USD) ist zu tief, weil die Bilder noch aus dem vorigen Durchgang zwischengespeichert waren. 0,034 USD ist umgerechnet.
- Nicht geprüft: die Fehlerquote gegen eine von Hand erstellte Abschrift. Die Zahlen messen Abweichung, nicht Fehler.

## Kontingent

Gemessen am 30.12.: Für 72 USD Listenpreis (Hidber, Justinger, Probe) stieg die Wochenanzeige von 47 auf 49 %. Die Anzeige kennt nur ganze Prozente, und dieses Gespräch lief mit; ein Prozentpunkt entspricht also mindestens rund 24 USD.

| übrige Chronik (rund 2640 Seiten ohne Probe und Deckel) | Listenpreis | Wochenkontingent |
|---|---|---|
| Sonnet «medium» | rund 90 USD | rund 2,5 Punkte, höchstens 4 |
| Opus «low» | rund 160 USD | rund 4,5 Punkte, höchstens 7 |

Dauer: 1 bis 1½ Stunden mit 18 Lesern (Hidber: 1573 Seiten in rund 35 Minuten). Das Kontingent wird am 4. Januar um 4 Uhr zurückgesetzt.

**Empfehlung: Opus für alle Bände.** Sonnet würde in der ganzen Chronik hochgerechnet rund 6000 Wörter mit falschem Zeichen liefern. Opus kostet dafür nur etwa zwei Punkte mehr.

## Was noch fehlt

1. **Lesung** (erledigt): Die frühere (qwen) trennt die Zeichen über den Vokalen nicht. Bei Justinger liess dieselbe Lesung an 37 Stellen Text aus, bei Anshelm ist Ähnliches zu erwarten. Vier Seiten sind gar nicht gelesen (Bd. 3 Bild 162 und 446, Bd. 5 Bild 129, Bd. 6 Bild 130).
2. **Gliederung** (erledigt): Kapitelüberschriften ohne Nummern, gruppiert nach Jahren (1474–1536). Neu nötig: Kapitel aus den Überschriften bilden, Jahr aus Kolumnentitel und Jahresüberschrift.
3. **Zählung der Handschrift** (sichtbar und auf der Bandseite erklärt, noch keine Verweisziele): Marken wie «[III 1383]» im Text; sie sollen als eigene Verweisstellen erhalten bleiben.
4. **Anmerkungen** (erledigt) am Fuss, je Seite neu gezählt; das kann die Pipeline schon.
5. **Register** in Bd. 6 (68 Seiten), **Einleitung** (36 Seiten): erledigt. **Wörterverzeichnis**: gelesen, nicht veröffentlicht.
6. **Verknüpfung:** Verweisnetz (713 Zitate von Anshelm sind erfasst), Reformation, Lesebuch.
7. **Rechte:** Text und Anmerkungen verantwortet E. Blösch (gest. 1900; Einleitung Bd. 6, S. XXX f.). Das Wörterverzeichnis (Bd. 6, S. 335 ff.) ist «bearbeitet von Andreas Fischer und Ferdinand Vetter» (Vetter gest. 1924; Todesjahr von Fischer nicht ermittelt). Bis das geklärt ist, fehlen das Wörterverzeichnis und die anschliessenden Bemerkungen zur Schreibung auf der Website (Bilder 380–419, `config.WITHHELD` in `qsg_print`).

Bilder sind keine mehr nötig: Alle sechs Bände liegen mit 1600 Pixeln Breite vor. Auf sechs Testseiten las Opus damit praktisch gleich wie in voller Grösse.

## Ablauf

1. Bd. 1 mit Opus lesen, übernehmen (`smr.adopt`), Lücken und Zeichen prüfen, Kontingent nachmessen.
2. Bd. 2–6 lesen; Vergleich mit der alten Lesung (`scripts/compare_readings.py`), auffällige Seiten am Bild ansehen.
3. Kapitel, Jahre, Handschriftenseiten und Anmerkungen; Stichprobe von 50 Kapiteln am Bild.
4. Register, TEI, Website neben Hidber und Justinger; Tests.
5. Verknüpfung mit Verweisnetz und Reformation; Veröffentlichung nach Freigabe.
