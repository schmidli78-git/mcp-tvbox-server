# Tool Reference (English)

All 25 tools are directly visible in `tools/list` and immediately callable.

---

## Receiver

### check_receiver_connection

Checks the receiver connection via OpenWebif.

**Parameters:** none

**Return:**
```json
{
  "url": "http://192.168.1.100",
  "reachable": true,
  "response_excerpt": "..."
}
```
On error: `{"url": "...", "reachable": false, "error": "..."}`

---

### get_current_channel_and_program

Returns the current channel and programme.

**Parameters:** none

**Return:**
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

Changes the receiver power state.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `standby` | bool | yes | `true` = standby, `false` = wake |

**Return:** `{"status": "request_sent", "message": "..."}`

---

## Channels

### list_bouquets

Lists TV or radio bouquets.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `service_type` | str | no | `"tv"` (default) or `"radio"` |

**Return:**
```json
[
  {"name": "Favourites", "bouquet_reference": "1:7:1:..."}
]
```

**Errors:** `ValueError` for invalid `service_type`, `RuntimeError` if no bouquets found.

---

### list_channels

Lists channels or searches by partial name.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `bouquet_reference` | str \| null | no | Restrict to bouquet (from `list_bouquets`) |
| `search` | str | no | Search (case-insensitive, number words normalised) |
| `limit` | int | no | 1..100 (default: 30) |
| `offset` | int | no | >= 0 (default: 0) |

**Return:**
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

Switches to a channel by exact service reference.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `service_reference` | str | yes | Exact reference from `list_channels` |

**Return:** `{"status": "request_sent", "message": "..."}`

---

### switch_to_channel_by_name

Switches to a channel by name – only when exactly one channel matches.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `channel_name` | str | yes | Channel name (partial search possible) |

**Return:**
- Unique match: `{"channel": "...", "status": "request_sent", "message": "..."}`
- Multiple matches: `{"status": "ambiguous", "matches": [...], "hint": "..."}`
- No match: `{"status": "not_found", "query": "...", "hint": "..."}`

---

## EPG

### get_epg_for_service

EPG events for one service over a time window.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `service_reference` | str | yes | Service reference |
| `start_unix` | int \| null | no | Unix timestamp (default: now) |
| `hours` | int | no | 1..48 (default: 6) |
| `limit` | int | no | 1..100 (default: 20) |
| `offset` | int | no | >= 0 (default: 0) |

**Return:**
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

EPG search across all channels or one optional channel.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `query` | str | yes | Search term |
| `only_upcoming` | bool | no | Default: `true` (only upcoming programmes) |
| `within_hours` | int \| null | no | 1..336 (time window from now) |
| `limit` | int | no | 1..100 (default: 10) |
| `offset` | int | no | >= 0 (default: 0) |
| `channel` | str \| null | no | Channel filter |

**Return:** like `get_epg_for_service`, plus `channel` and `service_reference` per item.

---

### watch_now

Switches to the channel currently broadcasting a programme with the given title.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `query` | str | yes | Programme title |

**Return:**
- Unique match: `{"channel": "...", "programme": "...", "status": "request_sent", "message": "..."}`
- Multiple: `{"status": "ambiguous", "matches": [...], "hint": "..."}`
- None: `{"status": "not_found", "query": "...", "hint": "..."}`

---

## Timers

### list_timers

Lists scheduled recordings and zap timers.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `title` | str \| null | no | Title filter (case-insensitive partial matching) |
| `channel` | str \| null | no | Channel filter |
| `date_from` | str \| null | no | YYYY-MM-DD |
| `date_until` | str \| null | no | YYYY-MM-DD |
| `include_completed` | bool | no | Default: `false` |
| `limit` | int | no | 1..100 (default: 20) |
| `offset` | int | no | >= 0 (default: 0) |

**Return:**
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

Creates a recording timer for one specific EPG event.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `event_id` | str | yes | From `search_epg` |
| `service_reference` | str | yes | From `search_epg` |
| `start_unix` | int | yes | From `search_epg` |
| `end_unix` | int | yes | From `search_epg` |
| `title` | str | yes | Recording title |
| `description` | str | no | Description |
| `pre_padding_min` | int | no | 0..30 (default: 2) |
| `post_padding_min` | int | no | 0..60 (default: 5) |

**Return:**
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

**Errors:** `ValueError` if `end_unix <= start_unix` or programme already ended.

---

### create_timer_by_name

Finds an upcoming programme by title and creates a timer.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `query` | str | yes | Title |
| `channel` | str \| null | no | Channel filter |
| `pre_padding_min` | int | no | 0..30 (default: 2) |
| `post_padding_min` | int | no | 0..60 (default: 5) |
| `which` | "ask" \| "next" | no | `"ask"` (default): refuse ambiguous; `"next"`: pick earliest upcoming |

**Return:** like `create_timer_by_event` or `{"status": "not_found"|"ambiguous"|"error", ...}`

---

### delete_timer

Deletes exactly one timer by exact identifiers.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `service_reference` | str | yes | From `list_timers` |
| `start_unix` | int | yes | From `list_timers` |
| `end_unix` | int | yes | From `list_timers` |

**Return:** `{"status": "request_sent", "message": "..."}`

---

### delete_timer_by_name

Deletes a timer by title – only when exactly one matches.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `title` | str | yes | Title (partial matching) |

**Return:**
- Unique match: `{"deleted": "...", "channel": "...", "status": "request_sent", "message": "..."}`
- Multiple: `{"status": "ambiguous", "matches": [...], "hint": "..."}`
- None: `{"status": "not_found", "query": "...", "hint": "..."}`

---

## Recordings

### list_recordings

Lists recordings with optional filters.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `title` | str \| null | no | Title filter |
| `channel` | str \| null | no | Channel filter |
| `date_from` | str \| null | no | YYYY-MM-DD |
| `date_until` | str \| null | no | YYYY-MM-DD |
| `limit` | int | no | 1..100 (default: 20) |
| `offset` | int | no | >= 0 (default: 0) |

**Return:**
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

Plays a recording by exact filename.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `filename` | str | yes | Exact name from `list_recordings`, must be inside `ENIGMA2_MOVIE_DIR` |

**Return:** `{"status": "request_sent", "title": "...", "channel": "...", "filename": "...", "message": "..."}`

**Errors:** `ValueError` if outside directory or not found.

---

### play_last_recording

Plays the most recently completed recording.

**Parameters:** none

**Return:** like `play_recording`, plus `"selection": "latest_completed_recording"`

**Errors:** `ValueError` if no completed recording available.

---

### play_recording_by_title

Plays a recording by title – only when exactly one matches.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `title` | str | yes | Title (partial matching, exact matches preferred) |

**Return:** like `play_recording` or `{"status": "not_found"|"ambiguous", ...}`

---

### delete_recording

Deletes a recording by exact filename.

**⚠️ Requires `TVBOX_ENABLE_DELETE_RECORDING=1`.**

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `filename` | str | yes | Exact name from `list_recordings` |

**Return:** `{"status": "request_sent", "deleted": "...", "channel": "...", "filename": "...", "message": "..."}`

**Errors:** `RuntimeError` if opt-in missing, `ValueError` if outside/not found.

---

### delete_recording_by_title

Deletes a recording by title – only when exactly one matches.

**⚠️ Requires `TVBOX_ENABLE_DELETE_RECORDING=1`.**

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `title` | str | yes | Title (partial matching, exact matches preferred) |

**Return:** like `delete_recording` or `{"status": "not_found"|"ambiguous", ...}`

---

## Remote control

### press_remote_key

Sends a supported remote-control key.

**Parameters:**
| Name | Type | Required | Description |
|------|------|----------|-------------|
| `key` | str | yes | e.g. `OK`, `EXIT`, `MENU`, `EPG`, `PLAY`, `PAUSE`, `STOP`, `UP`, `DOWN`, `LEFT`, `RIGHT`, `CHANNEL_UP`, `CHANNEL_DOWN`, `RED`, `GREEN`, `YELLOW`, `BLUE`, `0`-`9` |

**Return:** `{"status": "request_sent", "message": "..."}`

**Errors:** `ValueError` for unknown key.

---

### volume_up / volume_down / toggle_mute

Increase/decrease volume or toggle mute.

**Parameters:** none

**Return:** `{"status": "request_sent", "message": "..."}`