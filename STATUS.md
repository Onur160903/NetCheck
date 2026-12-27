# NetCheck · Stand 27.12.2026

## Lokale Prüfung

- Windows, Python 3.12.6. Alle 16 Tests bestanden. Die [Tests der Systemabfragen](./test_checks.py) prüfen TCP, die lokale Namensauflösung und die aktive IPv4-Routentabelle. Zusätzliche Tabellen testen mehrsprachige Windows-Ausgaben, Linux-Flags, konkurrierende Routen und unbekannte Formate.
- Der normale Terminalaufruf tauschte Daten auf dem eigenen Rechner aus, löste den lokalen Namen auf und erkannte eine IPv4-Standardroute mit Gateway. Die optionale Abfrage von `example.org` lieferte eine öffentliche Adresse.
- Der [Vergleich](./README.md#vorher-und-nachher-vergleichen) zeigte beim Zuschalten von `--dns` genau diese Änderung an. Zwei anschließende Prüfungen desselben Umfangs lieferten eine leere Änderungsliste. Der Versuch, eine vorhandene Datei zu überschreiben, endete mit Code 2.
- Die [Berichtstests](./test_report.py) prüfen die geschlossene Liste erlaubter Codes und die Reaktion auf unlesbare oder unerwartete Vergleichsdaten. Die [CI-Konfiguration](./.github/workflows/check.yml) umfasst Windows und Linux.

## Grenzen und nächster Versuch

Die [Routenprüfung](./checks.py) betrachtet die sichtbare IPv4-Tabelle. Ein Vergleich der Statuscodes erkennt keine Änderung von einem Gateway zu einem anderen, wenn beide dieselbe Art von Route liefern. Das ist eine bewusste Grenze der anonymisierten Ausgabe.

Ein nächster Versuch in einem isolierten Testsystem dauert geschätzt eine Stunde. Vergleiche eine reine IPv6-Konfiguration mit einer Dual-Stack-Verbindung. Eine separate IPv6-Routenprüfung könnte den Hinweis auf fehlendes IPv4 verständlicher machen. Prüfe dabei, ob beide Varianten ohne die Ausgabe von Schnittstellennamen unterscheidbar bleiben.
