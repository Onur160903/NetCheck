"""German CLI and a closed report format with no addresses or machine names."""
import argparse
import json
from pathlib import Path
import sys

from checks import diagnose

SCHEMA = "netcheck/1"
LABELS = {
    "tcp": "Lokale TCP-Verbindung",
    "localhost": "Lokaler Rechnername",
    "route": "IPv4-Standardroute",
    "dns": "Öffentlicher Name",
}
# Each message is static. No OS result, local file content or address is rendered.
MESSAGES = {
    "tcp": {
        "tcp_ok": ("OK", "Zwei lokale Sockets haben Daten ausgetauscht.", ""),
        "tcp_error": (
            "FEHLER", "Der lokale Datenaustausch ist fehlgeschlagen.",
            "Prüfe, ob die Umgebung lokale TCP-Verbindungen und freie Ports erlaubt.",
        ),
    },
    "localhost": {
        "local_ok": ("OK", "localhost verweist auf diesen Rechner.", ""),
        "local_other": (
            "PRÜFEN", "localhost liefert auch eine Adresse außerhalb des Rechners.",
            "Prüfe die Einträge für localhost in der Hosts-Datei und die lokale Namensauflösung.",
        ),
        "local_error": (
            "FEHLER", "localhost konnte nicht aufgelöst werden.",
            "Prüfe die lokale Namensauflösung. Vergleiche das Ergebnis mit dem TCP-Test.",
        ),
        "local_timeout": (
            "PRÜFEN", "Die lokale Namensauflösung benötigt mehr als vier Sekunden.",
            "Wiederhole den Test und prüfe den lokalen Resolver.",
        ),
    },
    "route": {
        "via_router": ("OK", "Die bevorzugte Standardroute enthält ein Gateway.", ""),
        "direct_route": ("OK", "Die bevorzugte Standardroute verläuft direkt über eine Schnittstelle.", ""),
        "mixed_routes": (
            "PRÜFEN", "Gleich gewichtete Standardrouten verwenden verschiedene Wege.",
            "Vergleiche die Routen der aktiven Netzwerkadapter und eines eventuell genutzten VPN.",
        ),
        "no_default": (
            "PRÜFEN", "Keine aktive IPv4-Standardroute gefunden.",
            "Prüfe Netzwerkverbindung und Gateway. Bei reinem IPv6 oder speziellen VPN-Routen kann das normal sein.",
        ),
        "route_unknown": (
            "OFFEN", "Die IPv4-Routentabelle konnte nicht ausgewertet werden.",
            "Prüfe die Route lokal mit route print -4 unter Windows oder ip -4 route unter Linux.",
        ),
    },
    "dns": {
        "dns_skipped": ("AUS", "Mit --dns zusätzlich example.org auflösen.", ""),
        "dns_ok": ("OK", "Der Systemresolver liefert eine öffentliche Adresse für example.org.", ""),
        "dns_other": (
            "PRÜFEN", "Für example.org kam keine öffentliche Adresse zurück.",
            "Prüfe die Regeln eines lokalen DNS-Filters, einer Hosts-Datei oder eines VPN.",
        ),
        "dns_error": (
            "FEHLER", "Der Systemresolver konnte example.org nicht auflösen.",
            "Prüfe zuerst die Verbindung und die Standardroute, dann die eingestellten DNS-Server.",
        ),
        "dns_timeout": (
            "PRÜFEN", "Nach vier Sekunden liegt keine Antwort für example.org vor.",
            "Wiederhole die Abfrage. Bleibt sie langsam, prüfe die Erreichbarkeit des eingestellten Resolvers.",
        ),
    },
}


def valid(data):
    return (isinstance(data, dict) and set(data) == set(LABELS) and
            all(isinstance(code, str) and code in MESSAGES[key] for key, code in data.items()))


def baseline(path):
    with path.open("rb") as file:
        raw = file.read(8193)
    if len(raw) > 8192:
        raise ValueError()
    doc = json.loads(raw)
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA or not valid(doc.get("checks")):
        raise ValueError()
    return doc["checks"]


def report(results, previous=None):
    if not valid(results) or (previous is not None and not valid(previous)):
        raise ValueError()
    doc = {"schema": SCHEMA, "checks": results}
    if previous is not None:
        doc["changes"] = {
            key: {"before": previous[key], "after": results[key]}
            for key in LABELS if previous[key] != results[key]
        }
    return doc


def as_text(doc):
    lines = ["NetCheck  /  Verbindungsprüfung", ""]
    for key, title in LABELS.items():
        state, detail, advice = MESSAGES[key][doc["checks"][key]]
        lines.append(f"[{state}] {title}")
        lines.append(f"  {detail}")
        if advice:
            lines.append(f"  {advice}")
    if "changes" in doc:
        changes = doc["changes"]
        lines.extend(["", "Vergleich mit der vorherigen Prüfung"])
        if not changes:
            lines.append("  Keine Änderung der geprüften Ergebnisse.")
        for key, difference in changes.items():
            lines.append(f"  {LABELS[key]}")
            for field, heading in [("before", "Vorher"), ("after", "Jetzt")]:
                description = MESSAGES[key][difference[field]][1]
                lines.append(f"    {heading:<8} {description}")
            if "dns_skipped" in difference.values():
                lines.append("    Die Auswahl des DNS-Tests hat sich geändert.")
    lines.extend(["", "Die Prüfung misst weder die Antwort des Routers noch die Verfügbarkeit einer Website."])
    return "\n".join(lines)


def exit_code(checks):
    return int(any(MESSAGES[key][code][0] not in ("OK", "AUS") for key, code in checks.items()))


def main():
    parser = argparse.ArgumentParser(description="Diagnose auf diesem Rechner mit anonymisierten Ergebnissen.")
    parser.add_argument("--dns", action="store_true", help="Zusätzlich example.org per Systemresolver auflösen")
    parser.add_argument("--json", action="store_true", help="Nur Statuscodes als JSON ausgeben")
    parser.add_argument("--save", type=Path, help="Bericht als neue JSON-Datei speichern")
    parser.add_argument("--compare", type=Path, help="Mit einer früheren JSON-Datei vergleichen")
    args = parser.parse_args()
    try:
        previous = baseline(args.compare) if args.compare else None
    except (OSError, ValueError, RecursionError):
        print("Vergleich nicht möglich. Verwende eine gültige NetCheck-Datei.", file=sys.stderr)
        return 2
    doc = report(diagnose(args.dns), previous)
    encoded = json.dumps(doc, indent=2)
    if args.save:
        try:
            with args.save.open("x", encoding="utf-8") as file:
                file.write(encoded + "\n")
        except OSError:
            print("Speichern fehlgeschlagen. Wähle eine neue Datei in einem beschreibbaren Ordner.", file=sys.stderr)
            return 2
    print(encoded if args.json else as_text(doc))
    return exit_code(doc["checks"])


if __name__ == "__main__":
    raise SystemExit(main())
