# MCP Server TV-Box

MCP-Server für Enigma2-Receiver (VU+, OpenATV, OpenWebif). Der Server spricht den Receiver über OpenWebif an und stellt seine Funktionen als MCP-Tools bereit – z. B. für Home Assistant oder andere MCP-Clients.

**Systemd-Service:** [mcp-tvbox-server.service](mcp-tvbox-server.service) (Beispiel für Dauerbetrieb)

**Transport:** Streamable HTTP (stateless)  
**Sprache der Doku:** Deutsch (vollständig) · [English](README.en.md)

---

## Funktionsumfang

25 MCP-Tools in sechs Bereichen:

| Bereich | Tools |
|---------|-------|
| Receiver | `check_receiver_connection`, `get_current_channel_and_program`, `set_standby` |
| Kanäle | `list_bouquets`, `list_channels`, `switch_channel`, `switch_to_channel_by_name` |
| EPG | `get_epg_for_service`, `search_epg`, `watch_now` |
| Timer | `list_timers`, `create_timer_by_event`, `create_timer_by_name`, `delete_timer`, `delete_timer_by_name` |
| Aufnahmen | `list_recordings`, `play_recording`, `play_last_recording`, `play_recording_by_title`, `delete_recording`, `delete_recording_by_title` |
| Fernbedienung | `press_remote_key`, `volume_up`, `volume_down`, `toggle_mute` |

Alle Tools sind direkt in `tools/list` sichtbar und unmittelbar aufrufbar.

**Sicherheitsstandard:** Das Löschen von Aufnahmen ist standardmäßig **deaktiviert** und muss explizit freigeschaltet werden (siehe [Konfiguration](docs/de/configuration.md)).

---

## Voraussetzungen

- Python 3.10 oder neuer
- Ein Enigma2-Receiver mit aktiviertem OpenWebif im selben LAN
- Abhängigkeiten: `mcp[cli]>=1.28,<2`, `httpx>=0.27,<1`

---

## Installation

```bash
unzip mcp-tvbox-server.zip
cd mcp-tvbox-server
python -m venv .venv
source .venv/bin/activate
pip install .
```

Entwicklungsinstallation:

```bash
pip install -e ".[dev]"
```

Vollständige Anleitung: [docs/de/installation.md](docs/de/installation.md)

---

## Schnellstart

1. **OpenWebif aktivieren** – auf dem Receiver unter *Menü → Setup → OpenWebif* oder per Webinterface. Test von der Server-Maschine aus:

   ```bash
   curl -i http://192.168.1.50/web/about
   ```

2. **Konfigurieren** – Umgebungsvariablen setzen oder `.env.example` als Vorlage verwenden:

   ```bash
   export ENIGMA2_URL="http://192.168.1.50"
   ```

3. **Starten:**

   ```bash
   python -m mcp_tvbox
   ```

   Der Server lauscht standardmäßig auf `0.0.0.0:8765` unter dem Pfad `/mcp`.

---

## Konfiguration

Alle Konfiguration erfolgt über Umgebungsvariablen. Wichtige Variablen:

| Variable | Standard | Beschreibung |
|----------|----------|--------------|
| `ENIGMA2_URL` | `http://192.168.1.50` | OpenWebif-Basis-URL des Receivers |
| `ENIGMA2_USER` / `ENIGMA2_PASSWORD` | *(leer)* | Optionale OpenWebif-Zugangsdaten |
| `ENIGMA2_MOVIE_DIR` | `/media/hdd/movie` | Verzeichnis der Aufnahmen |
| `ENIGMA2_TIMEOUT` | `12` | HTTP-Lese-/Schreib-Timeout (s) |
| `ENIGMA2_CONNECT_TIMEOUT` | `5` | Verbindungs-Timeout (s) |
| `ENIGMA2_RETRY_COUNT` | `3` | Anzahl Verbindungsversuche |
| `ENIGMA2_RETRY_DELAY` | `1.0` | Verzögerung zwischen Versuchen (s) |
| `MCP_HOST` | `0.0.0.0` | Bind-Adresse |
| `MCP_PORT` | `8765` | Port |
| `MCP_PATH` | `/mcp` | Streamable-HTTP-Pfad |
| `MCP_ALLOWED_HOSTS` | `localhost:8765,127.0.0.1:8765` | Erlaubte Host-Header (DNS-Rebinding-Schutz). **Wichtig:** Für Zugriff von Home Assistant oder anderen LAN-Geräten muss die Adresse **inklusive Port** eingetragen werden, z. B. `localhost:8765,127.0.0.1:8765,192.168.1.249:8765`. Auch ein DNS-Name (z. B. `kodi.local:8765`) ist möglich. |
| `MCP_LOG_LEVEL` | `INFO` | Log-Level |
| `MCP_LOG_FILE` | *(leer)* | Optionale Log-Datei |
| `TVBOX_ENABLE_DELETE_RECORDING` | `0` | Explizite Freigabe für `delete_recording` / `delete_recording_by_title` |

Vollständige Referenz: [docs/de/configuration.md](docs/de/configuration.md)

---

## MCP-Integration

In einem MCP-Clients, der Streamable HTTP unterstützt (z. B. Home Assistant), die folgende URL eintragen – mit der IP-Adresse der **Server-Maschine**, nicht des Receivers:

```
http://<IP-DER-SERVER-MASCHINE>:8765/mcp
```

---

## Sicherheit

- **DNS-Rebinding-Schutz** ist aktiviert; nur `MCP_ALLOWED_HOSTS` wird akzeptiert. Standardmässig sind nur `localhost:8765` und `127.0.0.1:8765` erlaubt – Zugriffe von anderen Geräten im LAN (z. B. Home Assistant) werden dadurch blockiert, solange die Server-Adresse nicht in `MCP_ALLOWED_HOSTS` eingetragen ist.
- **Aufnahmen löschen** ist standardmäßig deaktiviert (`TVBOX_ENABLE_DELETE_RECORDING=0`). Die Freigabe wird unmittelbar in der Löschfunktion geprüft und kann nicht umgangen werden.
- **Pfadvalidierung:** Aufnahmen müssen innerhalb von `ENIGMA2_MOVIE_DIR` liegen.
- **Keine Passwörter in Logs.**
- Der Server hat **keine eigene MCP-Authentifizierung**. Port 8765 nur im vertrauenswürdigen LAN freigeben (Firewall), niemals ins Internet port-forwarden.

Details: [SECURITY.md](SECURITY.md) · [docs/de/troubleshooting.md](docs/de/troubleshooting.md)

---

## Tool-Dokumentation

Vollständige Referenz aller Tools mit Parametern, Datentypen, Pflichtparametern, Beispielaufrufen, Rückgabeformaten und Fehlerfällen:

[docs/de/tools.md](docs/de/tools.md)

---

## Fehlerbehebung

[docs/de/troubleshooting.md](docs/de/troubleshooting.md)

---

## Lizenz

Dieses Projekt steht unter der **MIT-Lizenz** – siehe [LICENSE](LICENSE).