# rename-log Specification

## Purpose

Hält jede Umbenennung der Integration fest, damit sie nachvollziehbar bleibt und sich rückgängig machen lässt,
etwa wenn HA getrennte IDs und Namen selbst kann.

## Requirements

### Requirement: Protokoll
Jede Umbenennung durch die Integration SHALL mit alter ID, neuer ID, Zeitpunkt und Anlass (neu, Kurzname,
Bereich) im Speicher der Integration festgehalten werden und einen Neustart überstehen.

#### Scenario: Eintrag nach Umbenennung
- **WHEN** die Integration `sensor.buro_x_temperatur` in `sensor.office_x_temperature` umbenennt
- **THEN** enthält das Protokoll einen Eintrag mit beiden IDs, Zeit und Anlass „neu“
- Beleg: pytest `test_log_entry_written`

### Requirement: Rückgängig
Die Aktion `stable_ids.undo` SHALL die protokollierten Umbenennungen in umgekehrter Reihenfolge zurücknehmen,
für alle Geräte oder nur für ein angegebenes Gerät samt seinen Kind-Geräten. Ist eine alte ID inzwischen vergeben oder die Entität
verwendet, SHALL sie diese Entität auslassen und in der Antwort nennen.

#### Scenario: Alles zurück
- **GIVEN** drei protokollierte Umbenennungen
- **WHEN** `stable_ids.undo` ohne Gerät aufgerufen wird
- **THEN** tragen die drei Entitäten wieder ihre alten IDs und die Antwort listet sie
- Beleg: pytest `test_undo_all`

#### Scenario: Alte ID vergeben
- **GIVEN** die alte ID einer protokollierten Umbenennung gehört inzwischen einer anderen Entität
- **WHEN** `stable_ids.undo` aufgerufen wird
- **THEN** bleibt diese Entität unverändert und steht in der Antwort unter „ausgelassen“
- Beleg: pytest `test_undo_skips_taken`

#### Scenario: Ein Gerät samt Kind-Geräten
- **GIVEN** ein Switch mit Kurznamen und ein Port-Kindgerät, dessen Entität umbenannt wurde
- **WHEN** `stable_ids.undo` mit dem Switch als Gerät aufgerufen wird
- **THEN** trägt auch die Port-Entität wieder ihre alte ID
- Beleg: pytest `test_child_device_parts`

#### Scenario: Integration hält still
- **WHEN** `stable_ids.undo` Entitäten zurückbenannt hat
- **THEN** benennt die Integration sie nicht von sich aus erneut um, bis ihr Kurzname oder Bereich sich ändert
- Beleg: pytest `test_undo_not_reapplied`
