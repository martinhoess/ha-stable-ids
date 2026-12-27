# device-short-names Specification

## Purpose

Jedes Gerät bekommt einen englischen Kurznamen, aus dem der Geräteteil der Entity-IDs entsteht. Der Nutzer legt ihn
einmal je Gerät fest; Kind-Geräte bekommen ihn automatisch.

## Requirements

### Requirement: Form des Kurznamens
Ein Kurzname SHALL nur aus Kleinbuchstaben a–z, Ziffern und einzelnen Unterstrichen bestehen. Eingaben in
anderer Form SHALL die Integration dahin umschreiben (Umlaute als ae/oe/ue, ß als ss, Leer- und Sonderzeichen
als Unterstrich). Ein leerer Kurzname ist ungültig.

#### Scenario: Eingabe mit Umlaut und Leerzeichen
- **WHEN** der Nutzer „Kühlschrank Küche“ als Kurznamen eingibt
- **THEN** wird `kuehlschrank_kueche` gespeichert
- Beleg: pytest `test_short_name_normalised`

#### Scenario: Leere Eingabe
- **WHEN** der Nutzer nur Sonderzeichen eingibt
- **THEN** lehnt das Formular die Eingabe mit Fehlermeldung ab
- Beleg: pytest `test_short_name_empty_rejected`

### Requirement: Reparaturmeldung für neue Geräte
Für jedes Gerät ohne Kurznamen, das kein Kind-Gerät ist, SHALL eine Reparaturmeldung erscheinen. Ihr
Formular SHALL mit einem Vorschlag aus dem Originalnamen der Integration vorbelegt sein. Bestätigen speichert
den Kurznamen und schließt die Meldung. Der Kurzname SHALL auch bestehen bleiben, wenn das Gerät entfernt wird und
später mit derselben ID wiederkommt.

#### Scenario: Neues Gerät
- **WHEN** eine Integration das Gerät „USW-24-PoE“ anlegt, das der Nutzer „Switch Büro“ nennt
- **THEN** erscheint eine Reparaturmeldung zu „Switch Büro“ mit Vorschlag `usw_24_poe`
- Beleg: pytest `test_repair_issue_for_new_device`

#### Scenario: Bestätigen
- **WHEN** der Nutzer im Formular `switch_office` bestätigt
- **THEN** ist die Meldung weg und das Gerät hat den Kurznamen `switch_office`
- Beleg: pytest `test_repair_fix_flow_sets_short_name`

#### Scenario: Gerät entfernt
- **WHEN** ein Gerät mit offener Meldung entfernt wird
- **THEN** verschwindet auch die Meldung
- Beleg: pytest `test_repair_removed_with_device`

#### Scenario: Gerät kommt wieder
- **WHEN** ein Gerät mit Kurzname `switch_office` entfernt wird und wiederkommt
- **THEN** hat es weiter den Kurznamen `switch_office`, und es erscheint keine Meldung
- Beleg: pytest `test_short_name_survives_removal`

### Requirement: Kurzname für Kind-Geräte
Ein Kind-Gerät ohne eigenen Kurznamen SHALL automatisch den umgeschriebenen eigenen Namen als Kurznamen
bekommen, ohne Reparaturmeldung.

#### Scenario: Switch-Port
- **WHEN** das Kind-Gerät „Port 3 - RS1221“ entsteht
- **THEN** hat es den Kurznamen `port_3_rs1221`, und es gibt keine Reparaturmeldung dazu
- Beleg: pytest `test_child_device_auto_short_name`

### Requirement: Ändern über Konfigurieren
Über „Konfigurieren“ der Integration SHALL der Nutzer ein Gerät wählen und dessen Kurznamen setzen oder ändern
können, auch bei Kind-Geräten. Das Formular SHALL den aktuellen Kurznamen oder den Vorschlag zeigen.

#### Scenario: Kurzname ändern
- **GIVEN** Gerät mit Kurzname `fridge`
- **WHEN** der Nutzer ihn über Konfigurieren auf `kitchen_fridge` ändert
- **THEN** gilt `kitchen_fridge`, und die IDs werden nach `entity-id-naming` nachgezogen
- Beleg: pytest `test_options_flow_changes_short_name`

### Requirement: Kurznamen bleiben erhalten
Kurznamen SHALL einen Neustart und das Neuladen der Integration überstehen und dem Gerät folgen, nicht seinem
Namen.

#### Scenario: Neustart
- **GIVEN** Gerät mit Kurzname `fridge`
- **WHEN** HA neu startet und der Nutzer das Gerät umbenennt
- **THEN** hat es weiter den Kurznamen `fridge`
- Beleg: pytest `test_short_names_persist`
