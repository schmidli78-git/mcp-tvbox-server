# Tool-Referenz (Deutsch)

Alle 25 Tools sind direkt in `tools/list` sichtbar und unmittelbar aufrufbar.

---

## Receiver

### check_receiver_connection

Prüft die Receiver-Verbindung über OpenWebif.

**Parameter:** keine

**Rückgabe:**
```json
{
  "url": "http://192.168.1.100",
  "reachable": true,
  "response_excerpt": "..."
}
```
Bei Fehler: `{"url": "...", "reachable": false, "error": "..."}`

---

### get_current_channel_and_program

Liefert den aktuellen Kanal und das laufende Programm.

**Parameter:** keine

**Rückgabe:**
```json
{
  "servicename": "Das Erste HD",
  "servicereference": "1:0:1:...",
  "eventtitle": "Tagesschau",
  "eventdescription": "...",
  "eventstart": "1700000000",
  "eventduration": "900"
}
```

---

### set_standby

Ändert den Power-Status des Receivers.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `standby` | bool | ja | `true` = Standby, `false` = aufwecken |

**Rückgabe:** `{"status": "request_sent", "message": "..."}`

---

## Kanäle

### list_bouquets

Listet TV- oder Radio-Bouquets.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `service_type` | str | nein | `"tv"` (Standard) oder `"radio"` |

**Rückgabe:**
```json
[
  {"name": "Favoriten", "bouquet_reference": "1:7:1:..."}
]
```

**Fehler:** `ValueError` bei ungültigem `service_type`, `RuntimeError` wenn keine Bouquets gefunden.

---

### list_channels

Listet Kanäle oder sucht nach Teil des Namens.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `bouquet_reference` | str \| null | nein | Bouquet einschränken (aus `list_bouquets`) |
| `search` | str | nein | Suche (case-insensitive, Zahlwörter werden normalisiert) |
| `limit` | int | nein | 1..100 (Standard: 30) |
| `offset` | int | nein | >= 0 (Standard: 0) |

**Rückgabe:**
```json
{
  "items": [{"name": "...", "service_reference": "..."}],
  "total": 42,
  "limit": 30,
  "offset": 0,
  "has_more": true
}
```

---

### switch_channel

Wechselt zu einem Kanal per exakter Service-Referenz.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `service_reference` | str | ja | Exakte Referenz aus `list_channels` |

**Rückgabe:** `{"status": "request_sent", "message": "..."}`

---

### switch_to_channel_by_name

Wechselt zu einem Kanal per Name – nur wenn genau ein Kanal passt.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `channel_name` | str | ja | Kanalname (Teil-Suche möglich) |

**Rückgabe:**
- Eindeutiger Treffer: `{"channel": "...", "status": "request_sent", "message": "..."}`
- Mehrere Treffer: `{"status": "ambiguous", "matches": [...], "hint": "..."}`
- Keinen Treffer: `{"status": "not_found", "query": "...", "hint": "..."}`

---

## EPG

### get_epg_for_service

EPG-Events für einen Service in einem Zeitfenster.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `service_reference` | str | ja | Service-Referenz |
| `start_unix` | int \| null | nein | Unix-Timestamp (Standard: jetzt) |
| `hours` | int | nein | 1..48 (Standard: 6) |
| `limit` | int | nein | 1..100 (Standard: 20) |
| `offset` | int | nein | >= 0 (Standard: 0) |

**Rückgabe:**
```json
{
  "items": [{"event_id": "...", "title": "...", "start_unix": 123, "end_unix": 456, "start_time": "...", "end_time": "...", "duration_min": 45, "running": true, "description": "..."}],
  "total": 10,
  "limit": 20,
  "offset": 0,
  "has_more": false
}
```

---

### search_epg

EPG-Suche über alle Kanäle oder einen optionalen Kanal.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `query` | str | ja | Suchbegriff |
| `only_upcoming` | bool | nein | Standard: `true` (nur zukünftige Sendungen) |
| `within_hours` | int \| null | nein | 1..336 (Zeitfenster ab jetzt) |
| `limit` | int | nein | 1..100 (Standard: 10) |
| `offset` | int | nein | >= 0 (Standard: 0) |
| `channel` | str \| null | nein | Kanal-Filter |

**Rückgabe:** wie `get_epg_for_service`, zusätzlich `channel` und `service_reference` pro Item.

---

### watch_now

Wechselt zum Kanal, der eine Sendung mit dem given Titel gerade ausstrahlt.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `query` | str | ja | Sendungstitel |

**Rückgabe:**
- Eindeutiger Treffer: `{"channel": "...", "programme": "...", "status": "request_sent", "message": "..."}`
- Mehrere: `{"status": "ambiguous", "matches": [...], "hint": "..."}`
- Keinen: `{"status": "not_found", "query": "...", "hint": "..."}`

---

## Timer

### list_timers

Listet geplante Aufnahmen und Zap-Timer.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `title` | str \| null | nein | Titel-Filter (case-insensitive Teil-Matching) |
| `channel` | str \| null | nein | Kanal-Filter |
| `date_from` | str \| null | nein | YYYY-MM-DD |
| `date_until` | str \| null | nein | YYYY-MM-DD |
| `include_completed` | bool | nein | Standard: `false` |
| `limit` | int | nein | 1..100 (Standard: 20) |
| `offset` | int | nein | >= 0 (Standard: 0) |

**Rückgabe:**
```json
{
  "items": [{"service_reference": "...", "start_unix": 123, "end_unix": 456, "title": "...", "channel": "...", "status": "upcoming|running|completed|preparing|disabled"}],
  "total": 5,
  "limit": 20,
  "offset": 0,
  "has_more": false
}
```

---

### create_timer_by_event

Erstellt einen Aufnahme-Timer für ein bestimmtes EPG-Event.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `event_id` | str | ja | Aus `search_epg` |
| `service_reference` | str | ja | Aus `search_epg` |
| `start_unix` | int | ja | Aus `search_epg` |
| `end_unix` | int | ja | Aus `search_epg` |
| `title` | str | ja | Aufnahmetitel |
| `description` | str | nein | Beschreibung |
| `pre_padding_min` | int | nein | 0..30 (Standard: 2) |
| `post_padding_min` | int | nein | 0..60 (Standard: 5) |

**Rückgabe:**
```json
{
  "recording": "...",
  "event_id": "...",
  "service_reference": "...",
  "start_unix": 123,
  "end_unix": 456,
  "begin_unix": 120,
  "recording_end_unix": 460,
  "status": "request_sent",
  "message": "..."
}
```

**Fehler:** `ValueError` wenn `end_unix <= start_unix` oder Sendung bereits vorbei.

---

### create_timer_by_name

Such eine zukünftige Sendung per Titel und erstellt einen Timer.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `query` | str | ja | Titel |
| `channel` | str \| null | nein | Kanal-Filter |
| `pre_padding_min` | int | nein | 0..30 (Standard: 2) |
| `post_padding_min` | int | nein | 0..60 (Standard: 5) |
| `which` | "ask" \| "next" | nein | `"ask"` (Standard): bei Mehrfach-Treffern ablehnen; `"next"`: frühesten zukünftigen nehmen |

**Rückgabe:** wie `create_timer_by_event` oder `{"status": "not_found"|"ambiguous"|"error", ...}`

---

### delete_timer

Löscht genau einen Timer per exakter Identifikatoren.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `service_reference` | str | ja | Aus `list_timers` |
| `start_unix` | int | ja | Aus `list_timers` |
| `end_unix` | int | ja | Aus `list_timers` |

**Rückgabe:** `{"status": "request_sent", "message": "..."}`

---

### delete_timer_by_name

Löscht einen Timer per Titel – nur wenn genau einer passt.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `title` | str | ja | Titel (Teil-Matching) |

**Rückgabe:**
- Eindeutiger Treffer: `{"deleted": "...", "channel": "...", "status": "request_sent", "message": "..."}`
- Mehrere: `{"status": "ambiguous", "matches": [...], "hint": "..."}`
- Keinen: `{"status": "not_found", "query": "...", "hint": "..."}`

---

## Aufnahmen

### list_recordings

Listet Aufnahmen mit optionalen Filtern.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `title` | str \| null | nein | Titel-Filter |
| `channel` | str \| null | nein | Kanal-Filter |
| `date_from` | str \| null | nein | YYYY-MM-DD |
| `date_until` | str \| null | nein | YYYY-MM-DD |
| `limit` | int | nein | 1..100 (Standard: 20) |
| `offset` | int | nein | >= 0 (Standard: 0) |

**Rückgabe:**
```json
{
  "items": [{"filename": "/media/hdd/movie/...", "title": "...", "description": "...", "recording_date": "2026-12-24 20:15:00", "duration": 3600, "size": 1000000, "service_reference": "...", "servicename": "..."}],
  "total": 10,
  "limit": 20,
  "offset": 0,
  "has_more": false
}
```

---

### play_recording

Spielt eine Aufnahme per exaktem Dateinamen ab.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `filename` | str | ja | Exakter Name aus `list_recordings`, muss in `ENIGMA2_MOVIE_DIR` liegen |

**Rückgabe:** `{"status": "request_sent", "title": "...", "channel": "...", "filename": "...", "message": "..."}`

**Fehler:** `ValueError` wenn außerhalb des Verzeichners oder nicht gefunden.

---

### play_last_recording

Spielt die neueste abgeschlossene Aufnahme ab.

**Parameter:** keine

**Rückgabe:** wie `play_recording`, zusätzlich `"selection": "latest_completed_recording"`

**Fehler:** `ValueError` wenn keine abgeschlossene Aufnahme vorhanden.

---

### play_recording_by_title

Spielt eine Aufnahme per Titel ab – nur wenn genau eine passt.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `title` | str | ja | Titel (Teil-Matching, exakte Treffer bevorzugt) |

**Rückgabe:** wie `play_recording` oder `{"status": "not_found"|"ambiguous", ...}`

---

### delete_recording

Löscht eine Aufnahme per exaktem Dateinamen.

**⚠️ Erfordert `TVBOX_ENABLE_DELETE_RECORDING=1`.**

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `filename` | str | ja | Exakter Name aus `list_recordings` |

**Rückgabe:** `{"status": "request_sent", "deleted": "...", "channel": "...", "filename": "...", "message": "..."}`

**Fehler:** `RuntimeError` wenn Freigabe fehlt, `ValueError` wenn außerhalb/nicht gefunden.

---

### delete_recording_by_title

Löscht eine Aufnahme per Titel – nur wenn genau eine passt.

**⚠️ Erfordert `TVBOX_ENABLE_DELETE_RECORDING=1`.**

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `title` | str | ja | Titel (Teil-Matching, exakte Treffer bevorzugt) |

**Rückgabe:** wie `delete_recording` oder `{"status": "not_found"|"ambiguous", ...}`

---

## Fernbedienung

### press_remote_key

Sendet eine支持ierte Fernbedienungstaste.

**Parameter:**
| Name | Typ | Pflicht | Beschreibung |
|------|-----|---------|--------------|
| `key` | str | ja | z. B. `OK`, `EXIT`, `MENU`, `EPG`, `PLAY`, `PAUSE`, `STOP`, `UP`, `DOWN`, `LEFT`, `RIGHT`, `CHANNEL_UP`, `CHANNEL_DOWN`, `RED`, `GREEN`, `YELLOW`, `BLUE`, `0`-`9` |

**Rückgabe:** `{"status": "request_sent", "message": "..."}`

**Fehler:** `ValueError` bei unbekannter Taste.

---

### volume_up / volume_down / toggle_mute

Lautstärke erhöhen/verringern oder Stummschaltung umschalten.

**Parameter:** keine

**Rückgabe:** `{"status": "request_sent", "message": "..."}`