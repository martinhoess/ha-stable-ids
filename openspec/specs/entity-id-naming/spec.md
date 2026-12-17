# entity-id-naming Specification

## Purpose

Gibt Entitäten mit Gerät eine englische Entity-ID, die HAs Format-Einstellung folgt, während alle Namen in der
Server-Sprache bleiben. Regelt, wann umbenannt wird und wann ausdrücklich nicht.

## Requirements

### Requirement: Englische ID für neue Entitäten
Entsteht eine Entität mit Gerät, SHALL die Integration ihre ID sofort auf die englische Ziel-ID umbenennen,
sofern das Gerät einen Kurznamen hat und die Ziel-ID frei ist.

#### Scenario: Neuer Sensor im Büro
- **GIVEN** Bereich „Büro“ mit ID `office`, Gerät „Thermostat Schreibtisch“ mit Kurzname `desk_thermostat`, Server-Sprache de
- **WHEN** die Integration des Geräts einen Temperatursensor anlegt, den HA `sensor.buro_thermostat_schreibtisch_temperatur` nennen würde
- **THEN** heißt die Entität danach `sensor.office_desk_thermostat_temperature`
- **AND** ihr angezeigter Name bleibt deutsch
- Beleg: pytest `test_new_entity_renamed`

#### Scenario: Gerät ohne Kurzname
- **GIVEN** ein Gerät ohne bestätigten Kurznamen
- **WHEN** eine Entität dieses Geräts entsteht
- **THEN** behält sie die ID, die HA vergeben hat
- Beleg: pytest `test_no_short_name_no_rename`

### Requirement: Teile der Ziel-ID
Die Ziel-ID SHALL aus den Teilen in der Reihenfolge von HAs Einstellung „Entity ID format“ bestehen, wobei
Bereich durch die Bereichs-ID, Eltern-Gerät und Gerät durch ihre Kurznamen und Entität durch den englischen
Entitätsnamen ersetzt werden. Teile, die HA weglassen würde, SHALL auch die Integration weglassen.

#### Scenario: Format ohne Bereich
- **GIVEN** die Format-Einstellung enthält nur Gerät und Entität
- **WHEN** eine Entität entsteht
- **THEN** enthält die Ziel-ID keine Bereichs-ID
- Beleg: pytest `test_format_parts_respected`

#### Scenario: Gerät ohne Bereich
- **GIVEN** ein Gerät ohne Bereich
- **WHEN** eine seiner Entitäten entsteht
- **THEN** beginnt die Ziel-ID mit dem Kurznamen des Geräts
- Beleg: pytest `test_device_without_area`

#### Scenario: Kind-Gerät
- **GIVEN** Switch mit Kurzname `switch_office` und Kind-Gerät „Port 3 - RS1221“ im Bereich `office`
- **WHEN** das Kind-Gerät eine PoE-Leistungs-Entität bekommt
- **THEN** heißt sie `sensor.office_switch_office_port_3_rs1221_poe_power`
- Beleg: pytest `test_child_device_parts`

### Requirement: Englischer Entitätsname
Der Entitätsteil SHALL aus den englischen Übersetzungen der Integration stammen (Übersetzungsschlüssel samt
Platzhaltern, sonst Gerätklasse). Hat die Integration keine Übersetzung, SHALL der Name gelten, den sie selbst
setzt, auch über eine eigene `name`-Property. Gibt es weder noch, entfällt der Entitätsteil wie bei HA.

#### Scenario: Name mit Platzhalter
- **GIVEN** eine Entität mit Übersetzungsschlüssel, deren englische Vorlage „Socket {socket_id}“ lautet, Platzhalter `socket_id` = 2
- **WHEN** die Ziel-ID berechnet wird
- **THEN** endet sie auf `_socket_2`
- Beleg: pytest `test_translation_placeholders`

#### Scenario: Name aus der Gerätklasse
- **GIVEN** ein Sensor ohne eigenen Namen mit Gerätklasse `humidity`
- **WHEN** die Ziel-ID berechnet wird
- **THEN** endet sie auf `_humidity`
- Beleg: pytest `test_device_class_name`, `test_device_class_name_real_loader` (mit HAs echtem Übersetzungs-Loader)

#### Scenario: Deaktiviert angelegt
- **GIVEN** ein Sensor mit Gerätklasse `humidity`, der deaktiviert angelegt wird (HA schreibt „Luftfeuchtigkeit“ als Namen in die Registry)
- **WHEN** die Ziel-ID berechnet wird
- **THEN** endet sie trotzdem auf `_humidity`
- Beleg: pytest `test_disabled_device_class_english`

### Requirement: Eigene name-Property
Überschreibt die Klasse einer Entität `name` und ändert die Property den Namen gegenüber HAs eigener Berechnung,
SHALL wie bei HA dieser Name gelten. Reicht sie nur weiter (ZHA, Matter ohne Postfix), gilt der englische Name wie oben.
Liefert die Property keinen Namen, ist es die Hauptentität, und der Entitätsteil entfällt. Entspricht der Name dem der
Gerätklasse in der Server-Sprache, SHALL der englische Name der Gerätklasse gelten. Führt die Bibliothek der Integration
den englischen Namen neben dem übersetzten (Homematic(IP) Local) und zeigt die Property genau den übersetzten, SHALL der
englische gelten, ohne Teile, die die Übersetzung weglässt („State ch2“ wird „ch2“). Hängt die Property etwas an den
übersetzten Namen an („Helligkeit ch1“), SHALL nur der übersetzte Teil ersetzt werden. Trifft nichts davon zu und hat die
Entität einen Übersetzungsschlüssel, ist die Sprache des Namens unklar: dann SHALL sie ihre ID behalten und als „ohne
englischen Namen“ gemeldet werden.

#### Scenario: Name aus der Property
- **GIVEN** zwei Entitäten eines Geräts, deren Klasse `name` überschreibt („Power 1“, „Power 2“)
- **WHEN** die Ziel-IDs berechnet werden
- **THEN** enden sie auf `_power_1` und `_power_2`
- Beleg: pytest `test_name_property_used`

#### Scenario: Property reicht nur weiter
- **GIVEN** eine Entität, deren `name`-Property nur `super().name` zurückgibt, mit Gerätklasse `humidity`
- **WHEN** die Ziel-ID berechnet wird
- **THEN** endet sie auf `_humidity`, nicht auf `_luftfeuchtigkeit`
- Beleg: pytest `test_name_property_pass_through`

#### Scenario: Property mit Übersetzungsschlüssel
- **GIVEN** eine Entität mit eigener `name`-Property und Übersetzungsschlüssel
- **WHEN** sie angelegt wird
- **THEN** bleibt ihre ID, und `check` meldet „ohne englischen Namen“
- Beleg: pytest `test_name_property_with_translation_key_not_guessed`

#### Scenario: Bibliothek übersetzt selbst
- **GIVEN** ein Homematic-Gerät mit Kurzname `dryer`: ein Schalter ohne eigenen Namen, ein Sensor „Luftfeuchtigkeit“ mit
  Gerätklasse `humidity` und ein „Energiezähler“, dessen Datenpunkt englisch „Energy Counter“ heißt
- **WHEN** die Ziel-IDs berechnet werden
- **THEN** enden sie auf `dryer`, `dryer_humidity` und `dryer_energy_counter`
- Beleg: pytest `test_name_from_library`

#### Scenario: Übersetzter Name mit Zusatz
- **GIVEN** eine Entität mit Übersetzungsschlüssel `temperature`, deren Property „Temperatur ch1“ liefert
- **WHEN** die Ziel-ID berechnet wird
- **THEN** endet sie auf `_temperature_ch1`
- Beleg: pytest `test_translated_name_with_suffix`, `test_name_with_postfix` (Gerätklasse, gleiches Wort in beiden Sprachen)

#### Scenario: Später aktiviert
- **GIVEN** eine deaktiviert angelegte Entität, deren ID nur aus dem deutschen Namen in der Registry entstand
- **WHEN** jemand sie aktiviert und sie ihren ersten Zustand meldet
- **THEN** bekommt sie die englische Ziel-ID, sofern sie nirgends verwendet wird
- Beleg: pytest `test_enabled_later_gets_english_name`, `test_short_name_changed_before_enabled_entity_reports`

### Requirement: Nachziehen bei Kurzname und Bereich
Wird der Kurzname eines Geräts bestätigt oder geändert oder wechselt das Gerät seinen Bereich, SHALL die
Integration die IDs seiner Entitäten (und die seiner Kind-Geräte) neu berechnen und unbenutzte umbenennen.

#### Scenario: Kurzname bestätigt
- **GIVEN** ein Gerät mit drei Entitäten mit HA-IDs und ohne Kurzname
- **WHEN** der Kurzname bestätigt wird
- **THEN** tragen alle drei die englische Ziel-ID
- Beleg: pytest `test_confirm_renames_device_entities`

#### Scenario: Bereichswechsel
- **GIVEN** Gerät `fridge` im Bereich `kitchen` mit `sensor.kitchen_fridge_power`
- **WHEN** das Gerät in den Bereich `hall` wechselt
- **THEN** heißt die Entität `sensor.hall_fridge_power`
- Beleg: pytest `test_area_change_renames`

### Requirement: Verwendetes bleibt
Eine Entität, die eine Automation, ein Skript, eine Szene, eine Gruppe, eine Person oder ein gespeichertes
Dashboard nennt, SHALL die Integration nicht umbenennen. Das gilt nicht beim ersten Umbenennen direkt nach
dem Entstehen.

#### Scenario: In Automation verwendet
- **GIVEN** `sensor.kitchen_fridge_power` steht in einer Automation
- **WHEN** das Gerät in einen anderen Bereich wechselt
- **THEN** bleibt die ID unverändert und `check` meldet die Abweichung
- Beleg: pytest `test_used_in_automation_kept`

#### Scenario: Im Dashboard verwendet
- **GIVEN** die Entität steht in einem gespeicherten Dashboard
- **WHEN** der Kurzname des Geräts geändert wird
- **THEN** bleibt die ID unverändert
- Beleg: pytest `test_used_in_dashboard_kept`

#### Scenario: Dashboard nicht lesbar
- **GIVEN** ein Dashboard lässt sich nicht laden (anders als „nicht gespeichert“)
- **WHEN** der Kurzname des Geräts geändert wird
- **THEN** gilt die Entität als verwendet und behält ihre ID
- Beleg: pytest `test_dashboard_unreadable_counts_as_used`

### Requirement: Was nicht angefasst wird
Die Integration SHALL Entitäten ohne Gerät, Entitäten mit von Hand gesetzter ID und Entitäten, deren Ziel-ID
schon vergeben ist, nicht umbenennen. Sie SHALL nie eine Nummer anhängen, um eine Kollision aufzulösen.

#### Scenario: Helfer
- **WHEN** ein `input_boolean` „Küche Licht aus“ angelegt wird
- **THEN** behält er die ID, die HA vergibt
- Beleg: pytest `test_entity_without_device_untouched`

#### Scenario: Von Hand gesetzte ID
- **GIVEN** jemand hat die ID einer Entität in den Entitätseinstellungen geändert
- **WHEN** danach der Kurzname ihres Geräts geändert wird
- **THEN** bleibt die von Hand gesetzte ID
- Beleg: pytest `test_manual_id_kept`

#### Scenario: Von Hand auf die Ziel-ID gesetzt
- **GIVEN** jemand setzt die ID einer Entität von Hand auf genau die Ziel-ID, und eine Prüfung ist seither gelaufen
- **WHEN** danach der Kurzname ihres Geräts geändert wird
- **THEN** zieht die ID wieder mit
- Beleg: pytest `test_manual_id_matching_schema_follows`

#### Scenario: Kollision
- **GIVEN** die Ziel-ID `sensor.office_desk_thermostat_temperature` ist schon vergeben
- **WHEN** eine weitere Entität dieselbe Ziel-ID ergibt
- **THEN** behält sie ihre HA-ID, und eine Reparaturmeldung nennt beide Entitäten
- Beleg: pytest `test_collision_reported`
