# Konfiguration (Deutsch)

Alle Konfiguration erfolgt über Umgebungsvariablen. Der Server lädt keine `.env`-Datei automatisch.

## Receiver-Verbindung

| Variable | Standard | Beschreibung |
|----------|----------|--------------|
| `ENIGMA2_URL` | `http://192.168.1.50` | OpenWebif-Basis-URL. Trailing slash wird entfernt. |
| `ENIGMA2_USER` | *(leer)* | Benutzername für Basic Auth. Leer = keine Authentifizierung. |
| `ENIGMA2_PASSWORD` | *(leer)* | Passwort für Basic Auth. |
| `ENIGMA2_TIMEOUT` | `12` | HTTP-Lese-/Schreib-Timeout in Sekunden. |
| `ENIGMA2_CONNECT_TIMEOUT` | `5` | Verbindungs-Timeout in Sekunden. |
| `ENIGMA2_RETRY_COUNT` | `3` | Anzahl Verbindungsversuche (Minimum 1). Nur bei Verbindungsfehlern, nicht bei HTTP-Fehlern. |
| `ENIGMA2_RETRY_DELAY` | `1.0` | Basis-Verzögerung zwischen Versuchen in Sekunden. Exponentielles Verhalten: `DELAY * Versuch`. |
| `ENIGMA2_MOVIE_DIR` | `/media/hdd/movie` | Verzeichnis der Aufnahmen. Aufnahmen außerhalb dieses Verzeichners werden abgelehnt. |

## MCP-Server

| Variable | Standard | Beschreibung |
|----------|----------|--------------|
| `MCP_HOST` | `0.0.0.0` | Bind-Adresse. |
| `MCP_PORT` | `8765` | Port. |
| `MCP_PATH` | `/mcp` | Streamable-HTTP-Pfad. |
| `MCP_ALLOWED_HOSTS` | `localhost:8765,127.0.0.1:8765` | Komma-getrennte erlaubte Host-Header-Werte (DNS-Rebinding-Schutz). **Wichtig:** Für Zugriff von Home Assistant oder anderen LAN-Geräten muss die Adresse **inklusive Port** eingetragen werden, z. B. `localhost:8765,127.0.0.1:8765,192.168.1.249:8765`. Auch ein DNS-Name (z. B. `kodi.local:8765`) ist möglich. |
| `MCP_LOG_LEVEL` | `INFO` | Log-Level (DEBUG, INFO, WARNING, ERROR). |
| `MCP_LOG_FILE` | *(leer)* | Optionale Log-Datei. |

## Sicherheit

| Variable | Standard | Beschreibung |
|----------|----------|--------------|
| `TVBOX_ENABLE_DELETE_RECORDING` | `0` | Explizite Freigabe für `delete_recording` und `delete_recording_by_title`. Akzeptierte Werte: `1`, `true`, `yes` (case-insensitive). Alle anderen Werte = deaktiviert. |

## Beispiele

```bash
export ENIGMA2_URL="http://192.168.1.50"
export ENIGMA2_USER=""
export ENIGMA2_PASSWORD=""
export ENIGMA2_MOVIE_DIR="/media/hdd/movie"
export MCP_HOST="0.0.0.0"
export MCP_PORT="8765"
export MCP_PATH="/mcp"
export MCP_ALLOWED_HOSTS="localhost:8765,127.0.0.1:8765,192.168.1.249:8765"
python -m mcp_tvbox
```

## Hinweise

- Zugangsdaten werden niemals geloggt.
- Alle Tools sind direkt in `tools/list` sichtbar und unmittelbar aufrufbar.