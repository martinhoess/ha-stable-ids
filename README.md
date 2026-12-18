# ha-stable-ids

Home-Assistant-Integration `stable_ids`: Entitäten bekommen englische Entity-IDs, während Bereiche, Geräte und
Entitäten deutsche Namen tragen. Siri, Assist und Dashboards bleiben deutsch, Automationen und YAML lesen sich
englisch.

## Wie die ID entsteht

HA baut neue IDs aus den Namen in der Server-Sprache, bei Deutsch also `sensor.buro_thermostat_temperatur`.
`stable_ids` benennt jede neue Entität mit Gerät gleich danach um. Die Reihenfolge der Teile folgt HAs
Einstellung „Entity ID format“, ersetzt werden die Teile:

| Teil | HA nimmt | stable_ids nimmt |
|---|---|---|
| Bereich | Bereichsname („Büro“) | Bereichs-ID (`office`) |
| Eltern-Gerät, Gerät | Gerätename | Kurzname des Geräts |
| Entität | Name in der Server-Sprache | englischer Name aus den Übersetzungen der Integration |

Beispiel: `sensor.office_desk_thermostat_temperature`, angezeigt als „Thermostat Schreibtisch Temperatur“.

Den Kurznamen legt man einmal je Gerät fest. Für jedes neue Gerät erscheint unter Einstellungen › Reparaturen
eine Meldung mit vorbelegtem Vorschlag. Kind-Geräte (etwa Switch-Ports) bekommen ihn aus ihrem Namen. Ändern
lässt er sich über „Konfigurieren“ der Integration.

## Installation

Im Marketplace (früher HACS) `https://github.com/martinhoess/ha-stable-ids` als eigenes Repository vom Typ
*Integration* hinzufügen, **Stable IDs** installieren und Home Assistant neu starten. Danach unter Einstellungen ›
Geräte & Dienste die Integration **Stable IDs** hinzufügen, am besten vor allen anderen. Braucht Home Assistant 2026.12.

## Was die Integration nicht anfasst

- Entitäten ohne Gerät (Helfer, Template-Sensoren). Helfer englisch anlegen und danach deutsch umbenennen.
- IDs, die jemand von Hand geändert hat. Entspricht so eine ID genau dem Schema, zieht sie nach der nächsten Prüfung
  wieder mit.
- Entitäten, die eine Automation, ein Skript, eine Szene, Gruppe, Person oder ein Dashboard nennt, sobald es ums
  Nachziehen geht (Kurzname oder Bereich geändert). Node-RED und Templates sieht diese Prüfung nicht.
- Ziel-IDs, die schon vergeben sind. Dann gibt es eine Reparaturmeldung, kein `_2`.

Nach einer Geräteumbenennung bietet HA an, die Entity-IDs neu zu erzeugen. Wer das bestätigt, bekommt HAs deutsche
IDs, und `stable_ids` behandelt sie danach als von Hand gesetzt. Also ablehnen.

Deaktiviert angelegte Entitäten können eine ID in der Server-Sprache bekommen, wenn die Integration ihre Namen selbst
übersetzt (Homematic). Beim Aktivieren wird die ID neu berechnet. Startet Home Assistant dazwischen neu, bleibt sie,
und `check` meldet die Abweichung. Lässt sich der englische Name einer deaktivierten Entität nur am lebenden Objekt
berechnen (Homematic-Systemvariablen), meldet `check` das erst nach dem Aktivieren, außer die ID enthält schon ein
deutsches Wort mit Umlaut. Die Zeitplan-Schalter von Homematic(IP) Local behalten ihren deutschen Namen in der
ID, weil die Integration keinen englischen dafür führt.

## Aktionen

- `stable_ids.check` listet, was nicht dem Schema folgt. Dieselben Befunde erscheinen täglich als Reparaturmeldungen.
- `stable_ids.undo` nimmt protokollierte Umbenennungen zurück, für alle Geräte oder ein Gerät samt Kind-Geräten (Switch mit Ports).

Einmal pro Woche schaut die Integration nach
[feature-requests#5460](https://github.com/home-assistant/feature-requests/discussions/5460). Kann HA getrennte
IDs und Namen selbst, wird `stable_ids` überflüssig: dann `undo` und entfernen.

## Entwicklung

Tests laufen gegen `pytest-homeassistant` in derselben Version wie HA (siehe `requirements_test.txt`):

```bash
uv run -q --python 3.14 --no-project --with-requirements requirements_test.txt python -m pytest -q
```

Den englischen Entitätsnamen berechnet die Integration mit internen Methoden von `Entity`
(`_name_internal`, `_device_class_name_helper`). Nach jedem HA-Update: Pin in `requirements_test.txt` mitziehen
und Tests laufen lassen.

Lizenz: WTFPL.
