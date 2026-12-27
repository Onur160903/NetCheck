# NetCheck

**Wo hakt die Verbindung?** NetCheck unterscheidet einen lokalen TCP-Fehler, Probleme mit der Namensauflösung und eine fehlende IPv4-Standardroute. Vergleiche zwei Durchläufe, ohne IP-Adressen oder den Namen deines Rechners weiterzugeben.

## Schnellstart

Öffne unter Windows oder Linux ein Terminal im Projektordner. Python ab 3.11 genügt.

```sh
python netcheck.py
```

Der erste Lauf prüft nur auf diesem Rechner. Die lokale TCP-Probe erstellt einen vorübergehenden eigenen Server. Client und Server tauschen zwei Bytes über die Loopback-Schnittstelle aus. Anschließend fragt NetCheck den Systemresolver nach `localhost` und liest die aktive IPv4-Routentabelle.

Für einen zusätzlichen Test der öffentlichen Namensauflösung kannst du genau eine weitere Anfrage an den Systemresolver zulassen.

```sh
python netcheck.py --dns
```

Der Resolver erhält den öffentlichen Namen `example.org.`. Je nach System verwendet er einen lokalen Eintrag, eine gespeicherte Antwort oder DNS-Abfragen im Netzwerk. NetCheck ruft keine Website ab.

## Vorher und nachher vergleichen

Du möchtest herausfinden, ob sich ein Problem durch erneutes Verbinden mit deinem WLAN verändert hat. Führe den ersten Befehl während der Störung aus. Verwende den zweiten nach dem erneuten Verbinden. Beide Befehle prüfen denselben Umfang.

```sh
python netcheck.py --dns --save vorher.json
python netcheck.py --dns --compare vorher.json --save nachher.json
```

NetCheck überschreibt keine bestehende Datei. Für weitere Vergleiche wähle neue Dateinamen. Du kannst einen Wechsel der Prüfauswahl auch gefahrlos ausprobieren, indem du beim ersten Aufruf `--dns` weglässt. Der Vergleich kennzeichnet dann die zusätzlich ausgeführte Abfrage.

## Ergebnisse einordnen

| Beobachtung | Sinnvoller nächster Schritt |
| --- | --- |
| Die lokale TCP-Probe schlägt fehl. | Prüfe, ob deine Umgebung lokale TCP-Verbindungen und freie Ports erlaubt. |
| TCP funktioniert, aber die Auflösung von `localhost` scheitert. | Sieh dir die lokale Hosts-Datei und die Einstellungen der Namensauflösung an. |
| Die IPv4-Standardroute fehlt. | Prüfe die aktive Verbindung und die Gateway-Konfiguration. Andere Wege über IPv6, VPN oder spezielle Routen sind möglich. |
| Die Standardroute existiert, aber der öffentliche Name lässt sich nicht auflösen. | Prüfe den eingestellten Resolver und gegebenenfalls DNS-Filter. Eine einzelne fehlgeschlagene Abfrage hat mehrere mögliche Ursachen. |

Die Routenprüfung liest unter Windows `route print -4` und unter Linux `/proc/net/route`. Sie vergleicht die Metrik aktiver Standardrouten in der erkannten Tabelle. Ein Gateway-Eintrag sagt nur, wie Pakete weitergeleitet werden sollen. Die tatsächliche Erreichbarkeit des Routers, Richtlinienrouting, IPv6-Standardrouten und die Funktionsfähigkeit einer Anwendung bleiben offen.

## Bericht zum Teilen

```sh
python netcheck.py --json
```

Beispiel für einen Lauf ohne öffentliche Namensabfrage.

```json
{
  "schema": "netcheck/1",
  "checks": {
    "tcp": "tcp_ok",
    "localhost": "local_ok",
    "route": "via_router",
    "dns": "dns_skipped"
  }
}
```

Die JSON-Ausgabe enthält ausschließlich vordefinierte Statuscodes. Mit `--compare` kommt `changes` für die Änderungen hinzu. Die Codes, ihre Bedeutung und die Handlungsempfehlungen stehen in [netcheck.py](./netcheck.py). Rohdaten wie Adressen, Gerätenamen, Netzwerkadapter und die Routentabelle bleiben außerhalb des Berichts. Vergleiche die Codes selbst, bevor du einen Bericht teilst. Ein Status wie `via_router` verrät bereits etwas über die Art der Verbindung.

| Exitcode | Bedeutung |
| --- | --- |
| 0 | Alle gewählten Prüfungen sind unauffällig. |
| 1 | Mindestens ein Befund oder eine offene Prüfung braucht Aufmerksamkeit. |
| 2 | Der Aufruf, die Vergleichsdatei oder der Speicherort ist ungültig. |

## Tests

```sh
python -B -m unittest -v
```

Der Testlauf verwendet eine lokale TCP-Verbindung, die Namensauflösung von `localhost`, die aktuelle Routentabelle und selbst erstellte Tabellen für Grenzfälle. Er benötigt keine öffentliche DNS-Abfrage. [Prüfprotokoll und Grenzen](./STATUS.md)
