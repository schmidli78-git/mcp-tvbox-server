# Fehlerbehebung (Deutsch)

## Server startet nicht

### "Address already in use"

Port 8765 ist bereits belegt. Änderung über `MCP_PORT`:

```bash
export MCP_PORT=8766
python -m mcp_tvbox
```

### "ModuleNotFoundError: No module named 'mcp_tvbox'"

Das Paket ist nicht installiert. Prüfen:

```bash
pip install -e .
python -c "import mcp_tvbox; print(mcp_tvbox.__version__)"
```

---

## Receiver nicht erreichbar

### "OpenWebif unter ... nicht erreichbar"

1. Prüfen, ob der Receiver im LAN erreichbar ist:

   ```bash
   curl -i http://192.168.1.100/web/about
   ```

2. `ENIGMA2_URL` prüfen (korrekte IP, kein Trailing slash).

3. Firewall prüfen: Port 80 (oder 443) zum Receiver freigeben.

4. Retry-Verhalten prüfen: `ENIGMA2_RETRY_COUNT`, `ENIGMA2_RETRY_DELAY`.

---

## HTTP-Fehler

### "OpenWebif HTTP 401"

Authentifizierung erforderlich. `ENIGMA2_USER` und `ENIGMA2_PASSWORD` setzen.

### "OpenWebif HTTP 403/404"

Endpunkt nicht verfügbar oder falsche URL. OpenWebif-Version und URL prüfen.

---

## Tools funktionieren nicht

### "OpenWebif response was not valid XML"

1. OpenWebif-Version prüfen (getestet mit OpenWebif 1.4.2).
2. Receiver-Log prüfen.
3. Endpunkt manuell testen: `curl http://192.168.1.100/web/getcurrent`

### "Deleting recordings is disabled"

`TVBOX_ENABLE_DELETE_RECORDING=1` setzen:

```bash
export TVBOX_ENABLE_DELETE_RECORDING=1
python -m mcp_tvbox
```

### "Recording not found"

Dateiname muss exakt aus `list_recordings` stammen und innerhalb von `ENIGMA2_MOVIE_DIR` liegen.

---

## MCP-Client verbindet nicht

### "Connection refused"

1. Server läuft? `python -m mcp_tvbox`
2. Port freigeben? Firewall prüfen.
3. URL korrekt? `http://<SERVER-IP>:8765/mcp`

### "403 Forbidden"

Host-Header nicht in `MCP_ALLOWED_HOSTS`. Hinzufügen:

```bash
export MCP_ALLOWED_HOSTS="192.168.1.109:8765,localhost:8765,127.0.0.1:8765,mein-host:8765"
```

---

## Logs prüfen

```bash
export MCP_LOG_LEVEL=DEBUG
export MCP_LOG_FILE=/tmp/mcp_tvbox.log
python -m mcp_tvbox
tail -f /tmp/mcp_tvbox.log
```

---

## Tests ausführen

```bash
pytest tests/ -v
```

Alle 84 Tests sollten bestehen.