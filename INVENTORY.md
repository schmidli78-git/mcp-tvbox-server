# MCP Server TV-Box – Bestandsaufnahme (Phase 1)

**Erstellt:** 2026-12-24  
**Projekt:** mcp-tvbox-server.py (77.469 Bytes)  
**Status:** Vollständige Analyse des bestehenden Projekts

---

## 1. Projektübersicht

Das Projekt ist ein MCP-Server für Enigma2-Receiver (VU+, OpenATV, OpenWebif).  
Der Server kommuniziert über HTTP mit dem Receiver und stellt MCP-Tools für Fernbedienung, Kanäle, EPG, Timer und Aufnahmen bereit.

**Architektur:**
- Ein Hauptskript: `mcp-tvbox-server.py`
- FastMCP-basiert mit Streamable HTTP
- Konfiguration über Umgebungsvariablen
- Tool-Sichtbarkeitsverwaltung (DIRECT / SEARCHABLE / DISABLED)

---

## 2. MCP-Tools (Vollständige Liste)

### 2.1 Receiver-Tools

| Tool-Name | Beschreibung | Parameter | Rückgabe |
|-----------|--------------|-----------|----------|
| `check_receiver_connection` | Prüft Receiver-Verbindung | keine | `{url, reachable, response_excerpt/error}` |
| `get_current_channel_and_program` | Aktueller Kanal und Programm | keine | `{e2servicename, e2servicereference, e2eventtitle, ...}` |
| `set_standby` | Standby-Modus | `standby: bool` | `{status, message}` |

### 2.2 Kanal-Tools

| Tool-Name | Beschreibung | Parameter | Rückgabe |
|-----------|--------------|-----------|----------|
| `list_bouquets` | Bouquets auflisten | `service_type: str = "tv"` | `[{name, bouquet_reference}]` |
| `list_channels` | Kanäle auflisten/suchen | `bouquet_reference: str?, search: str, limit: int=30, offset: int=0` | `{items, total, limit, offset, has_more}` |
| `switch_channel` | Zu Kanal wechseln | `service_reference: str` | `{status, message}` |
| `switch_to_channel_by_name` | Zu Kanal nach Name wechseln | `channel_name: str` | `{channel, status, message}` oder `{status: "not_found/ambiguous", ...}` |

### 2.3 EPG-Tools

| Tool-Name | Beschreibung | Parameter | Rückgabe |
|-----------|--------------|-----------|----------|
| `get_epg_for_service` | EPG für einen Service | `service_reference: str, start_unix: int?, hours: int=6, limit: int=20, offset: int=0` | `{items, total, limit, offset, has_more}` |
| `search_epg` | EPG durchsuchen | `query: str, only_upcoming: bool=True, within_hours: int?, limit: int=10, offset: int=0, channel: str?` | `{items, total, limit, offset, has_more}` |
| `watch_now` | Zu laufender Sendung wechseln | `query: str` | `{channel, programme, status, message}` oder `{status: "not_found/ambiguous", ...}` |

### 2.4 Timer-Tools

| Tool-Name | Beschreibung | Parameter | Rückgabe |
|-----------|--------------|-----------|----------|
| `list_timers` | Timer auflisten | `title: str?, channel: str?, date_from: str?, date_until: str?, include_completed: bool=False, limit: int=20, offset: int=0` | `{items, total, limit, offset, has_more}` |
| `create_timer_by_event` | Timer aus EPG-Event erstellen | `event_id: str, service_reference: str, start_unix: int, end_unix: int, title: str, description: str="", pre_padding_min: int=2, post_padding_min: int=5` | `{recording, event_id, service_reference, start_unix, end_unix, begin_unix, recording_end_unix, status, message}` |
| `create_timer_by_name` | Timer nach Name erstellen | `query: str, channel: str?, pre_padding_min: int=2, post_padding_min: int=5, which: Literal["ask", "next"]="ask"` | `{recording, ...}` oder `{status: "not_found/ambiguous/error", ...}` |
| `delete_timer` | Timer löschen | `service_reference: str, start_unix: int, end_unix: int` | `{status, message}` |
| `delete_timer_by_name` | Timer nach Titel löschen | `title: str` | `{deleted, channel, status, message}` oder `{status: "not_found/ambiguous", ...}` |

### 2.5 Aufnahme-Tools

| Tool-Name | Beschreibung | Parameter | Rückgabe |
|-----------|--------------|-----------|----------|
| `list_recordings` | Aufnahmen auflisten | `title: str?, channel: str?, date_from: str?, date_until: str?, limit: int=20, offset: int=0` | `{items, total, limit, offset, has_more}` |
| `play_recording` | Aufnahme abspielen | `filename: str` | `{status, title, channel, filename, message}` |
| `play_last_recording` | Letzte Aufnahme abspielen | keine | `{status, title, channel, filename, message, selection}` |
| `play_recording_by_title` | Aufnahme nach Titel abspielen | `title: str` | `{title, status, message}` oder `{status: "not_found/ambiguous", ...}` |
| `delete_recording` | Aufnahme löschen | `filename: str` | `{status, deleted, channel, filename, message}` |
| `delete_recording_by_title` | Aufnahme nach Titel löschen | `title: str` | `{title, status, deleted, channel, filename, message}` oder `{status: "not_found/ambiguous", ...}` |

### 2.6 Fernbedienungs-Tools

| Tool-Name | Beschreibung | Parameter | Rückgabe |
|-----------|--------------|-----------|----------|
| `press_remote_key` | Taste senden | `key: str` | `{status, message}` |
| `volume_up` | Lautstärke erhöhen | keine | `{status, message}` |
| `volume_down` | Lautstärke verringern | keine | `{status, message}` |
| `toggle_mute` | Stumm umschalten | keine | `{status, message}` |

### 2.7 Infrastruktur-Tools

| Tool-Name | Beschreibung | Parameter | Rückgabe |
|-----------|--------------|-----------|----------|
| `search_tools` | Tools suchen | `query: str, limit: int=5, offset: int=0` | `{tools, total_matches, limit, offset, has_more}` |
| `execute_tool` | Tool ausführen | `tool_name: str, arguments: dict?` | `{tool_name, result}` |

---

## 3. Konfigurationsvariablen

### 3.1 Receiver-Verbindung

| Variable | Standard | Beschreibung |
|----------|----------|--------------|
| `ENIGMA2_URL` | `http://192.168.1.100` | OpenWebif Basis-URL |
| `ENIGMA2_USER` | `""` | Benutzername (optional) |
| `ENIGMA2_PASSWORD` | `""` | Passwort (optional) |
| `ENIGMA2_TIMEOUT` | `12` | HTTP-Timeout (Sekunden) |
| `ENIGMA2_CONNECT_TIMEOUT` | `5` | Verbindungs-Timeout (Sekunden) |
| `ENIGMA2_RETRY_COUNT` | `3` | Anzahl Verbindungsversuche |
| `ENIGMA2_RETRY_DELAY` | `1.0` | Verzögerung zwischen Versuchen (Sekunden) |
| `ENIGMA2_MOVIE_DIR` | `/media/hdd/movie` | Verzeichnis für Aufnahmen |

### 3.2 MCP-Server

| Variable | Standard | Beschreibung |
|----------|----------|--------------|
| `MCP_HOST` | `0.0.0.0` | Bind-Adresse |
| `MCP_PORT` | `8765` | Port |
| `MCP_PATH` | `/mcp` | Streamable HTTP Pfad |
| `MCP_ALLOWED_HOSTS` | `192.168.1.109:8765,localhost:8765,127.0.0.1:8765` | Erlaubte Host-Header |
| `MCP_LOG_LEVEL` | `INFO` | Log-Level |
| `MCP_LOG_FILE` | `""` | Log-Datei (optional) |

### 3.3 Tool-Sichtbarkeit

| Variable | Standard | Beschreibung |
|----------|----------|--------------|
| `TVBOX_DIRECT_TOOLS` | `get_current_channel_and_program,switch_to_channel_by_name,search_epg,create_timer_by_name,set_standby,press_remote_key,list_timers,play_last_recording` | Direkt sichtbare Tools |
| `TVBOX_DISABLED_TOOLS` | `volume_up,volume_down,toggle_mute,delete_recording` | Deaktivierte Tools |
| `TVBOX_ENABLE_DELETE_RECORDING` | `0` | Explizite Freigabe für Löschen |

---

## 4. OpenWebif-Endpunkte

| Endpunkt | Verwendung | Parameter |
|----------|------------|-----------|
| `/web/about` | Receiver-Status prüfen | keine |
| `/web/getcurrent` | Aktuelles Programm | keine |
| `/web/getallservices` | Alle Services | keine |
| `/web/getservices` | Services/Bouquets | `sRef: str` |
| `/web/zap` | Kanal wechseln | `sRef: str` |
| `/web/epgservice` | EPG für Service | `sRef: str, time: int, endTime: int` |
| `/web/epgsearch` | EPG durchsuchen | `search: str, endtime: int?` |
| `/web/timerlist` | Timer auflisten | keine |
| `/web/timeradd` | Timer erstellen | `sRef, begin, end, name, description, eit, justplay, afterevent, dirname, tags` |
| `/web/timerdelete` | Timer löschen | `sRef, begin, end` |
| `/web/movielist` | Aufnahmen auflisten | `dirname: str` |
| `/web/moviedelete` | Aufnahme löschen | `sRef: str` |
| `/web/powerstate` | Standby | `newstate: int` |
| `/web/remotecontrol` | Fernbedienung | `command: int` |

---

## 5. Abhängigkeiten

**requirements.txt:**
```
mcp[cli]>=1.28,<2
httpx>=0.27,<1
```

**Verwendete Python-Bibliotheken:**
- `mcp.server.fastmcp` – FastMCP-Framework
- `mcp.server.transport_security` – Transport-Sicherheit
- `httpx` – HTTP-Client
- `pydantic` – Validierung (Field, ValidationError)
- `xml.etree.ElementTree` – XML-Parsing
- `logging` – Logging
- `time` – Zeit-Formatierung
- `os` – Umgebungsvariablen
- `re` – Reguläre Ausdrücke
- `json` – JSON-Serialisierung
- `inspect` – Inspektion
- `atexit` – Cleanup
- `dataclasses` – Datenklassen

---

## 6. Sicherheitsprüfungen

### 6.1 Löschen von Aufnahmen

- **Standard:** Deaktiviert
- **Aktivierung:** `TVBOX_ENABLE_DELETE_RECORDING=1`
- **Prüfung:** Unmittelbar in `delete_recording` und `delete_recording_by_title`
- **Schutz:** Kein direkter MCP-Aufruf kann die Freigabe umgehen

### 6.2 Dateisystem-Schutz

- **Aufnahmen:** Müssen im konfigurierten `MOVIE_DIR` liegen
- **Validierung:** `os.path.commonpath()` prüft Pfad
- **Fehler:** `ValueError` bei ungültigem Pfad

### 6.3 Netzwerk-Schutz

- **DNS-Rebinding:** Aktiviert (`enable_dns_rebinding_protection=True`)
- **Host-Header:** Whitelist über `MCP_ALLOWED_HOSTS`
- **Origins:** Automatisch aus Hosts abgeleitet

### 6.4 Authentifizierung

- **Optional:** Benutzername/Passwort über Umgebungsvariablen
- **HTTPX:** Basic Auth wenn Benutzer gesetzt

---

## 7. Externe Schnittstellen

### 7.1 OpenWebif XML-Formate

**Services:**
```xml
<e2service>
  <servicename>Name</servicename>
  <servicereference>1:0:1:...</servicereference>
</e2service>
```

**EPG Events:**
```xml
<e2event>
  <eventtitle>Titel</eventtitle>
  <eventdescription>Beschreibung</eventdescription>
  <eventstart>1234567890</eventstart>
  <eventduration>3600</eventduration>
  <eventid>12345</eventid>
</e2event>
```

**Timer:**
```xml
<e2timer>
  <servicename>Kanal</servicename>
  <servicereference>1:0:1:...</servicereference>
  <timebegin>1234567890</timebegin>
  <timeend>1234567900</timeend>
  <state>0</state>
</e2timer>
```

**Recordings:**
```xml
<e2movie>
  <filename>movie.ts</filename>
  <title>Titel</title>
  <length>3600</length>
  <filesize>1000000</filesize>
</e2movie>
```

### 7.2 Action-Response

```xml
<e2state>True</e2state>
<e2statetext>Erfolgreich</e2statetext>
```

Oder:
```xml
<e2result>True</e2result>
<e2resulttext>Erfolgreich</e2resulttext>
```

---

## 8. Zuordnungstabelle (Altes → Neues Modul)

| Alter Funktionsname | Alter Tool-Name | Neues Modul | Status |
|---------------------|-----------------|-------------|--------|
| `check_receiver_connection` | `check_receiver_connection` | `tools/receiver.py` | Zu erhalten |
| `get_current_channel_and_program` | `get_current_channel_and_program` | `tools/receiver.py` | Zu erhalten |
| `set_standby` | `set_standby` | `tools/receiver.py` | Zu erhalten |
| `list_bouquets` | `list_bouquets` | `tools/channels.py` | Zu erhalten |
| `list_channels` | `list_channels` | `tools/channels.py` | Zu erhalten |
| `switch_channel` | `switch_channel` | `tools/channels.py` | Zu erhalten |
| `switch_to_channel_by_name` | `switch_to_channel_by_name` | `tools/channels.py` | Zu erhalten |
| `get_epg_for_service` | `get_epg_for_service` | `tools/epg.py` | Zu erhalten |
| `search_epg` | `search_epg` | `tools/epg.py` | Zu erhalten |
| `watch_now` | `watch_now` | `tools/epg.py` | Zu erhalten |
| `list_timers` | `list_timers` | `tools/timers.py` | Zu erhalten |
| `create_timer_by_event` | `create_timer_by_event` | `tools/timers.py` | Zu erhalten |
| `create_timer_by_name` | `create_timer_by_name` | `tools/timers.py` | Zu erhalten |
| `delete_timer` | `delete_timer` | `tools/timers.py` | Zu erhalten |
| `delete_timer_by_name` | `delete_timer_by_name` | `tools/timers.py` | Zu erhalten |
| `list_recordings` | `list_recordings` | `tools/recordings.py` | Zu erhalten |
| `play_recording` | `play_recording` | `tools/recordings.py` | Zu erhalten |
| `play_last_recording` | `play_last_recording` | `tools/recordings.py` | Zu erhalten |
| `play_recording_by_title` | `play_recording_by_title` | `tools/recordings.py` | Zu erhalten |
| `delete_recording` | `delete_recording` | `tools/recordings.py` | Zu erhalten |
| `delete_recording_by_title` | `delete_recording_by_title` | `tools/recordings.py` | Zu erhalten |
| `press_remote_key` | `press_remote_key` | `tools/remote.py` | Zu erhalten |
| `volume_up` | `volume_up` | `tools/remote.py` | Zu erhalten |
| `volume_down` | `volume_down` | `tools/remote.py` | Zu erhalten |
| `toggle_mute` | `toggle_mute` | `tools/remote.py` | Zu erhalten |
| `search_tools` | `search_tools` | **Entfernen** | Zu entfernen |
| `execute_tool` | `execute_tool` | **Entfernen** | Zu entfernen |

---

## 9. Hilfsfunktionen

| Funktion | Verwendung | Neues Modul |
|----------|------------|-------------|
| `parse(xml)` | XML parsen | `helpers/xml.py` |
| `records(xml, tag)` | XML-Records extrahieren | `helpers/xml.py` |
| `normalize_service_record(row, reference_field)` | Service-Record normalisieren | `helpers/formatting.py` |
| `action_result(xml)` | Action-Response interpretieren | `helpers/xml.py` |
| `_find_recording(filename)` | Aufnahme finden | `tools/recordings.py` |
| `current_info()` | Aktuelles Programm | `tools/receiver.py` |
| `_fmt_time(ts)` | Zeit formatieren | `helpers/formatting.py` |
| `_with_event_times(row)` | EPG-Zeiten hinzufügen | `helpers/formatting.py` |
| `_with_timer_times(row)` | Timer-Zeiten normalisieren | `helpers/formatting.py` |
| `all_services()` | Alle Services laden | `tools/channels.py` |
| `_norm(text)` | Text normalisieren | `helpers/formatting.py` |
| `_channel_variant_name(name)` | Kanal-Variante normalisieren | `helpers/formatting.py` |
| `_channel_items(bouquet_reference, search)` | Kanal-Items laden | `tools/channels.py` |
| `_parse_recording_duration(value)` | Aufnahme-Dauer parsen | `helpers/formatting.py` |
| `_all_recordings()` | Alle Aufnahmen laden | `tools/recordings.py` |

---

## 10. Zu entfernende Bestandteile

### 10.1 Tool-Sichtbarkeitsverwaltung

**Entfernen:**
- `DIRECT_TOOLS`
- `SEARCHABLE_TOOLS`
- `DISABLED_TOOLS`
- `TVBOX_DIRECT_TOOLS`
- `TVBOX_DISABLED_TOOLS`
- `searchable`-Eigenschaften
- `visibility`-Eigenschaften
- `search_tools`
- `execute_tool`
- Eigene Filterung von `tools/list`
- Dynamische Tool-Suche und Tool-Ausführung
- `TVBoxFastMCP`-Klasse (überschreibt `list_tools`)
- `_available_tools()`
- `_visible_followups()`
- `_registered_tool_schema()`
- `_catalog()`
- `EXECUTE_TOOL_DESCRIPTION`

### 10.2 Konfigurationsvariablen

**Entfernen:**
- `TVBOX_DIRECT_TOOLS`
- `TVBOX_DISABLED_TOOLS`
- `TVBOX_ENABLE_DELETE_RECORDING` (bleibt für Sicherheitsfreigabe)

---

## 11. Abhängigkeits-Inventar

### 11.1 Python-Pakete

| Paket | Version | Verwendung |
|-------|---------|------------|
| `mcp[cli]` | `>=1.28,<2` | FastMCP-Framework |
| `httpx` | `>=0.27,<1` | HTTP-Client |
| `pydantic` | (via mcp) | Validierung |

### 11.2 Standardbibliothek

- `os`, `sys`, `logging`, `time`, `re`, `json`, `inspect`, `atexit`
- `xml.etree.ElementTree`
- `dataclasses`, `typing`

---

## 12. Baseline-Tests (Geplant)

### 12.1 Test-Kategorien

1. **Konfiguration**
   - Umgebungsvariablen lesen
   - Standardwerte
   - Fehlerbehandlung

2. **HTTP-Client**
   - Verbindung aufbauen
   - Retry-Verhalten
   - Timeout-Behandlung
   - Authentifizierung

3. **XML-Parsing**
   - Gültige XML-Antworten
   - Ungültige XML-Antworten
   - Record-Extraktion

4. **Kanal-Tools**
   - Sender auflisten
   - Bouquets auflisten
   - Sender wechseln
   - Suche nach Namen

5. **EPG-Tools**
   - EPG für Service
   - EPG-Suche
   - Zeitfenster-Filter

6. **Timer-Tools**
   - Timer auflisten
   - Timer erstellen
   - Timer löschen

7. **Aufnahme-Tools**
   - Aufnahmen auflisten
   - Aufnahme abspielen
   - Aufnahme löschen (mit Freigabe)

8. **Fernbedienung**
   - Tasten senden
   - Lautstärke
   - Mute

9. **Sicherheitsprüfungen**
   - Löschen von Aufnahmen
   - Pfad-Validierung
   - DNS-Rebinding

---

## 13. Nächste Schritte

1. ✅ Vollständige Analyse des bestehenden Projekts
2. ✅ Inventar aller Tools, Konfiguration, Abhängigkeiten
3. ✅ Zuordnungstabelle erstellt
4. ⏭️ Baseline-Tests erstellen
5. ⏭️ Phase 2: Modularisierung beginnen

---

**Ende der Bestandsaufnahme (Phase 1)**