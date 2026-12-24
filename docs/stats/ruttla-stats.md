# Ruttla-Statistik — gesamt

Stand 2026-12-04T06:54:26Z · erfasst seit 2026-10-30T09:40:44Z · Format `ruttla-stats/1`

## Bilanz

```
Bilanz seit 2026-10-30 (34 Tage, 1.300 Scans, 80 Projekte)
  Probleme gefunden  4.520 verschiedene · 94 Regeln · in 74 von 80 Projekten
  davon behoben      629 (13,9 %) · offen 3.891
  Regressionen       141 × wieder aufgetreten und erneut gemeldet
  Läufe mit Stopp    255 von 1.300 Scans hatten einen blockierenden Befund
  Neu gefunden       7 / 30 / 90 Tage / gesamt: 143 / 3.451 / 4.520 / 4.520
```

## Zeitraum: gesamt

| Kennzahl | gesamt | lokal | CI |
|---|---:|---:|---:|
| Scans | 1300 | 1300 | 0 |
| Projekte | 80 | 80 | 0 |
| Dateien | 524543 | 524543 | 0 |
| Checks ausgeführt | 140614 | 140614 | 0 |
| Befunde | 46325 | 46325 | 0 |
| blockierend | 2194 | 2194 | 0 |
| neu | 4520 | 4520 | 0 |
| weiter vorhanden | 41664 | 41664 | 0 |
| wieder aufgetreten | 141 | 141 | 0 |
| behoben | 770 | 770 | 0 |
| unbestimmt | 36539 | 36539 | 0 |

## Regeln

| | Scans | Befunde | blockierend | neu | behoben | wieder |
|---|---:|---:|---:|---:|---:|---:|
| `brand.hardcoded_in_display` | 1237 | 9773 | 228 | 753 | 184 | 1 |
| `apple.print_in_production` | 547 | 5194 | 0 | 430 | 5 | 0 |
| `i18n.string_concatenation` | 1232 | 3397 | 0 | 229 | 12 | 0 |
| `web.emoji_in_display_text` | 638 | 2606 | 0 | 263 | 25 | 0 |
| `i18n.catalog_key_parity` | 1232 | 2465 | 0 | 387 | 0 | 0 |
| `quality.duplicate_literal_list` | 1232 | 2349 | 0 | 110 | 17 | 2 |
| `i18n.orphan_catalog_keys` | 1232 | 2076 | 0 | 141 | 4 | 0 |
| `web.a11y_missing_label` | 638 | 1828 | 0 | 107 | 15 | 0 |
| `apple.string_localized_in_swiftui` | 547 | 1334 | 1334 | 292 | 83 | 0 |
| `godot.hardcoded_ui_text` | 499 | 1115 | 0 | 47 | 6 | 0 |

… 84 weitere im JSON-Export.

## Pakete

| | Scans | Befunde | blockierend | neu | behoben | wieder |
|---|---:|---:|---:|---:|---:|---:|
| `universal` | 1287 | 24093 | 719 | 2400 | 460 | 141 |
| `web` | 639 | 9117 | 19 | 839 | 111 | 0 |
| `apple` | 551 | 8311 | 1443 | 904 | 147 | 0 |
| `godot` | 504 | 4737 | 13 | 363 | 49 | 0 |
| `python` | 1162 | 35 | 0 | 6 | 3 | 0 |
| `raspberry` | 4 | 32 | 0 | 8 | 0 | 0 |

## Fehlerklassen

| | Scans | Befunde | blockierend | neu | behoben | wieder |
|---|---:|---:|---:|---:|---:|---:|
| `brand` | 1237 | 9883 | 229 | 770 | 187 | 1 |
| `web` | 639 | 9117 | 19 | 839 | 111 | 0 |
| `i18n` | 1232 | 8793 | 0 | 1101 | 27 | 1 |
| `apple` | 1041 | 8311 | 1443 | 904 | 147 | 0 |
| `godot` | 504 | 4737 | 13 | 363 | 49 | 0 |
| `quality` | 1271 | 3529 | 354 | 208 | 191 | 139 |
| `docs` | 1232 | 745 | 2 | 193 | 25 | 0 |
| `gate` | 1233 | 599 | 5 | 38 | 14 | 0 |
| `ci` | 1232 | 137 | 0 | 7 | 0 | 0 |
| `secrets` | 1233 | 123 | 18 | 11 | 3 | 0 |

… 9 weitere im JSON-Export.

## Projekte (lokale ID)

| | Scans | Befunde | blockierend | neu | behoben | wieder |
|---|---:|---:|---:|---:|---:|---:|
| `8524731f30fe2778` | 40 | 9034 | 91 | 625 | 29 | 25 |
| `5f9c552af4bff8e3` | 33 | 7394 | 4 | 501 | 9 | 0 |
| `07b2c4a18ab4bf8d` | 77 | 6881 | 1 | 368 | 24 | 1 |
| `11f5d4eb285dafde` | 122 | 6617 | 79 | 125 | 84 | 40 |
| `0c70ec0aa826cd84` | 21 | 5439 | 1542 | 1073 | 156 | 2 |
| `943d1ea106546c26` | 42 | 1788 | 2 | 167 | 12 | 0 |
| `bc0eb5c12f8f6f63` | 10 | 1728 | 2 | 188 | 6 | 0 |
| `812e9ef42e837e20` | 58 | 1668 | 0 | 52 | 22 | 0 |
| `e7c077c1be533628` | 183 | 1260 | 19 | 65 | 48 | 0 |
| `e45f7fb779a6df60` | 18 | 1134 | 17 | 80 | 13 | 0 |

… 64 weitere im JSON-Export.

## Hinweise

- Nur Läufe ab Aktivierung; nichts hochgerechnet. Scans im Temp-Verzeichnis (Testläufe, Wegwerf-Klone) zählen nicht.
- behoben = Regel lief gemessen, Datei im Prüfbereich und noch vorhanden, Befund weg. Sonst unbestimmt.
- Projekte sind lokale Zufalls-IDs; Pfade und Repo-Namen werden nicht gespeichert.
- Bilanz zählt verschiedene Fingerabdrücke über alle Läufe, nicht Befunde je Scan; „gefunden“ schließt Probleme ein, die beim ersten Scan schon da waren.
