# Phase 1 – Abschlussbericht: Bestandsaufnahme und Referenzverhalten

**Datum:** 2026-12-24  
**Status:** ✅ Abgeschlossen

---

## 1. Durchgeführte Änderungen

### Neue Dateien

| Datei | Inhalt |
|-------|--------|
| `INVENTORY.md` | Vollständige Bestandsaufnahme: alle Tools, Parameter, Rückgabeformate, OpenWebif-Endpunkte, Konfigurationsvariablen, Sicherheitsprüfungen, Abhängigkeiten, Zuordnungstabelle |
| `PHASE1_REPORT.md` | Dieser Bericht |
| `tests/conftest.py` | Test-Fixtures: lädt das Originalskript als Modul, bereitgestellt simulierte HTTP-Antworten |
| `tests/fixtures/*.xml` | 10 XML-Fixtures (Services, Bouquets, EPG, Timer, Aufnahmen, Actions, ungültiges XML) |
| `tests/test_config.py` | 6 Tests für Konfiguration |
| `tests/test_client.py` | 5 Tests für HTTP-Client (Retry, Fehler, XML) |
| `tests/test_receiver.py` | 6 Tests für Receiver-Tools |
| `tests/test_channels.py` | 18 Tests für Kanal-Tools |
| `tests/test_epg.py` | 10 Tests für EPG-Tools |
| `tests/test_timers.py` | 17 Tests für Timer-Tools |
| `tests/test_recordings.py` | 15 Tests für Aufnahme-Tools inkl. Löschfreigabe |
| `tests/test_remote.py` | 7 Tests für Fernbedienung |
| `tests/test_mcp.py` | 9 Tests für MCP-Registrierung und Sichtbarkeit |

### Geänderte Dateien

Keine. Das Originalskript `mcp-tvbox-server.py` wurde **nicht verändert**.

---

## 2. Testergebnisse

**Gesamt: 93 Tests, 93 bestanden, 0 fehlgeschlagen** (Laufzeit ~0,7 s)

```
tests/test_config.py       6/6  bestanden
tests/test_client.py       5/5  bestanden
tests/test_receiver.py     6/6  bestanden
tests/test_channels.py    18/18 bestanden
tests/test_epg.py         10/10 bestanden
tests/test_timers.py      17/17 bestanden
tests/test_recordings.py  15/15 bestanden
tests/test_remote.py       7/7  bestanden
tests/test_mcp.py          9/9  bestanden
```

### Abgedeckte Referenzverhaltensweisen

- **Senderabfragen:** alle Services, Deduplizierung nach Referenz, Pagination, Suche (case-insensitive, Zahlwörter-Normalisierung, HD-Varianten-Logik, exakte Treffer vor HD)
- **Senderwechsel:** `/web/zap` mit korrekten Parametern, leere Referenz wird abgelehnt
- **Bouquet-Abfragen:** TV und Radio mit korrekten sRef-Parametern, ungültiger Typ wird abgelehnt
- **EPG-Suche:** Zeitfenster-Filter, `only_upcoming`, Kanal-Filter, Sortierung, Pagination
- **Timererstellung:** korrekte Parameter (begin/end mit Padding, eit, dirname), vergangene Sendungen abgelehnt, ungültige Zeitbereiche abgelehnt
- **Timeränderungen/-löschung:** `/web/timerdelete` mit exakten Parametern, `delete_timer_by_name` mit Eindeutigkeit
- **Aufnahmen auflisten:** Titel-/Kanal-/Datumsfilter, Sortierung, Dauer-Parsing (MM:SS, HH:MM:SS, Sekunden)
- **Wiedergabe:** Pfad-Validierung (nur innerhalb MOVIE_DIR), `play_last_recording` wählt neueste abgeschlossene
- **Löschfreigabe:** standardmäßig deaktiviert (`RuntimeError`), Aktivierung über `TVBOX_ENABLE_DELETE_RECORDING=1`, Freigabe kann nicht umgangen werden
- **Fernbedienung:** Tastencodes, Namens-Normalisierung, unbekannte Tasten abgelehnt
- **Standby:** newstate 5 (an) / 4 (aus)
- **Verbindungsfehler:** Retry-Verhalten, Erschöpfung nach RETRY_COUNT, HTTP-Fehler
- **Ungültige XML-Antworten:** `RuntimeError` mit klarer Meldung
- **MCP-Sichtbarkeit:** Direct-Tools in `tools/list`, Searchable-Tools verborgen, Disabled-Tools nicht registriert, `search_tools`/`execute_tool` immer direkt verfügbar

---

## 3. Tests, die mangels Receiver nicht real ausgeführt werden können

Folgende Verhalten sind nur mit simulierten HTTP-Antworten (Fixtures) getestet. Für den echten Receiver müssen sie nach Phase 8 live verifiziert werden:

| Bereich | Grund |
|---------|-------|
| Service-List-Fallback-Endpunkte (`/web/getservices` mit bouquets.tv) | Ob die Fallback-Kette auf dem echten Receiver greift, ist offen |
| EPG-Endpunkte (`/web/epgservice`, `/web/epgsearch`) | Parameter-Namen (`time`, `endTime`, `search`, `endtime`) sind vom beobachteten OpenATV 6.4 / OpenWebif 1.4.2-Format abgeleitet, aber nicht live verifiziert |
| Timer-Erstellung (`/web/timeradd`) | Vollständige Parameterliste (justplay, afterevent, tags) nicht live geprüft |
| powerstate-Werte (4/5) | Nicht live verifiziert |
| Remote-Key-Codes (KEYS-Tabelle) | Nicht live verifiziert |
| Volume-Keys (115/114/113) | Nicht live verifiziert |
| `moviedelete`-Verhalten | Nicht live verifiziert |
| XML-Varianten anderer Images | Nur OpenATV 6.4-Formate getestet |

---

## 4. Erhaltene Funktionen

Alle 25 Fachtools und 2 Infrastruktur-Tools sind dokumentiert und durch Baseline-Tests abgesichert (siehe `INVENTORY.md`, Zuordnungstabelle).

---

## 5. Noch offene Probleme

1. **`execute_tool`-Dispatcher** nutzt `mcp._tool_manager` (interne Struktur) – in Phase 3 zu ersetzen durch reguläre FastMCP-Registrierung (Dispatcher entfällt komplett).
2. **`TVBoxFastMCP.list_tools()`**-Überschreibung filtert direkt – in Phase 3 zu entfernen.
3. **Startup-Check** prüft `mcp._tool_manager.get_tool()` für alle Tools – muss in Phase 3 angepasst werden.
4. **README.md** ist veraltet: nennt Tools (`find_channels`, `create_recording_timer`), die nicht existieren, und nennt `server.py` statt `mcp-tvbox-server.py`.
5. **`.env`** enthält reale IP-Adressen – darf nicht ins Release (Phase 8).
6. **`mcp_tvbox_server.log`** im Archiv – darf nicht ins Release (Phase 8).

---

## 6. Nächster Arbeitsschritt

**Phase 2 – Modularisierung:** Das Hauptskript schrittweise in die Zielstruktur überführen (`src/mcp_tvbox/` mit `config.py`, `client.py`, `server.py`, `registry.py`, `tools/`, `helpers/`). Fachlogik unverändert übernehmen, gemeinsame Funktionen zentralisieren, nach jedem Teilschritt die Baseline-Tests ausführen.

---

## 7. Hinweis zur Testumgebung

- Python 3.14.4, mcp 1.30.0, httpx 0.29.0, pytest 9.2.0 (venv `.venv/`)
- Tests laden das Originalskript per `importlib` – keine Änderung am Referenzcode
- Ein bekannter Harmless-Warning (`coroutine never awaited`) entsteht bewusst im Awaitable-Test