# id-check Specification

## Purpose

Zeigt in HA, wo IDs nicht dem Schema folgen, und meldet, wenn sich bei HA-Diskussion #5460 etwas tut, damit die
Integration abgeschaltet werden kann.

## Requirements

### Requirement: Prüfaktion
Die Aktion `stable_ids.check` SHALL eine Liste von Befunden als Antwort liefern. Befundarten: Gerät ohne
Kurzname, Kollision, verwendete Entität mit abweichender ID, unbenutzte Entität mit abweichender ID, Entität ohne
englischen Namen, Helfer mit ID aus einem Namen mit Umlaut. Jeder Befund nennt Art, Entität oder Gerät und die erwartete ID, wo es eine gibt.

#### Scenario: Alles in Ordnung
- **GIVEN** alle Geräte haben Kurznamen und alle Entitäten mit Gerät tragen ihre Ziel-ID
- **WHEN** `stable_ids.check` aufgerufen wird
- **THEN** ist die Liste der Befunde leer
- Beleg: pytest `test_check_clean`; Prüfschritt `.claude/verify.md` auf der Testinstanz

#### Scenario: Helfer mit deutscher ID
- **WHEN** es `input_boolean.kuche_licht_aus` mit dem Namen „Küche Licht aus“ gibt
- **THEN** enthält die Antwort einen Befund „Helfer mit Umlaut-ID“ für diese Entität
- Beleg: pytest `test_check_helper_umlaut`

#### Scenario: Abweichend, aber unbenutzt
- **GIVEN** eine Entität, deren Ziel-ID beim Anlegen vergeben war und inzwischen frei ist, und nichts verwendet sie
- **WHEN** `stable_ids.check` aufgerufen wird
- **THEN** lautet der Befund „weicht ab“, nicht „verwendet“; die Meldung rät, den Kurznamen erneut zu bestätigen
- Beleg: pytest `test_check_mismatch_not_used`

#### Scenario: Deaktiviert ohne englischen Namen
- **GIVEN** eine deaktivierte Entität, deren englischer Name sich nur am lebenden Objekt berechnen lässt (Homematic-Systemvariable)
- **WHEN** `stable_ids.check` aufgerufen wird
- **THEN** gibt es für sie keinen Befund „ohne englischen Namen“; beim Aktivieren wird die ID neu berechnet
- **AND** steckt ein Wort mit Umlaut aus ihrem Namen in der ID, bleibt der Befund
- Beleg: pytest `test_check_disabled_no_english_name_skipped`, `test_check_disabled_umlaut_id_reported`

#### Scenario: Deaktiviert mit abweichender ID
- **GIVEN** eine deaktivierte Entität, deren ID von der berechenbaren Ziel-ID abweicht
- **WHEN** `stable_ids.check` aufgerufen wird
- **THEN** bleibt der Befund „weicht ab“: auch ausgeschaltete Entitäten sollen richtig heißen
- Beleg: pytest `test_check_disabled_mismatch_reported`

### Requirement: Befunde als Reparaturmeldungen
Die Integration SHALL einmal täglich und nach dem Start prüfen und jeden Befund außer „Gerät ohne Kurzname“
(das hat seine eigene Meldung) als Reparaturmeldung zeigen. Behobene Befunde SHALL ihre Meldung beim nächsten
Prüfen verlieren.

#### Scenario: Befund behoben
- **GIVEN** eine Reparaturmeldung für einen Helfer mit Umlaut-ID
- **WHEN** der Helfer eine ID ohne Umlaut-Rest bekommt und geprüft wird
- **THEN** ist die Meldung weg
- Beleg: pytest `test_repairs_follow_findings`

### Requirement: Wochenprüfung #5460
Einmal pro Woche SHALL die Integration den öffentlichen Stand der Diskussion home-assistant/feature-requests#5460
abrufen. Hat sich die Zahl der Kommentare oder der Zustand seit dem letzten Abruf geändert, SHALL eine
Reparaturmeldung mit Link erscheinen. Ein fehlgeschlagener Abruf SHALL keine Meldung erzeugen und nur
protokolliert werden.

#### Scenario: Neuer Kommentar
- **GIVEN** beim letzten Abruf hatte #5460 drei Kommentare
- **WHEN** der Abruf vier Kommentare liefert
- **THEN** erscheint die Meldung „Neues in #5460“ mit Link
- Beleg: pytest `test_watch_5460_new_comment` (die Meldung übersteht einen Neustart, und nach „Ignorieren“
  erscheint beim nächsten neuen Stand trotzdem wieder eine)

#### Scenario: GitHub nicht erreichbar
- **WHEN** der Abruf fehlschlägt
- **THEN** gibt es keine Meldung, und der gespeicherte Stand bleibt
- Beleg: pytest `test_watch_5460_offline`
