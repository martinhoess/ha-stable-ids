# ha-stable-ids — Verify-Kontrakt

## Prüfen

```bash
uv run -q --python 3.14 --no-project --with-requirements requirements_test.txt python -m pytest -q
uvx -q ruff check --select F,E9,B custom_components tests
```

- `requirements_test.txt` pinnt `pytest-homeassistant` auf die HA-Version, gegen die getestet wird. Das alte Paket
  `pytest-homeassistant-custom-component` endet bei 2026.10.4 und wird nicht verwendet.
- Stand 2026-12-17: 51 Tests grün. Die Zahl zieht mit jedem neuen Test mit.
- Die GitHub-Prüfung (`.github/workflows/validate.yml`) führt dazu `hassfest` und die HACS-Prüfung aus.

## Ausrollen

GitHub-Release mit der Version aus `manifest.json` anlegen, danach im Marketplace aktualisieren und HA neu starten.

## Live-Prüfung

Die Aktion `stable_ids.check` liefert keine Befunde außer `no_short_name` für Geräte ohne bestätigten Kurznamen, und
der Eintrag ist geladen. Grün belegt nicht:

- Verweise aus Templates und Node-RED: Die HA-Suche sieht sie nicht, `stable_ids` kann solche Entitäten beim
  Nachziehen umbenennen.
- Fehlt der Speicher, steigt nur die Zahl `no_short_name`, rot wird nichts.
- Entitäten mit Flag „von Hand“ fallen aus der Prüfung, solange ihre ID vom Schema abweicht.
