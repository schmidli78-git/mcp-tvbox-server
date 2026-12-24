# Troubleshooting (English)

## Server does not start

### "Address already in use"

Port 8765 is already in use. Change via `MCP_PORT`:

```bash
export MCP_PORT=8766
python -m mcp_tvbox
```

### "ModuleNotFoundError: No module named 'mcp_tvbox'"

The package is not installed. Check:

```bash
pip install -e .
python -c "import mcp_tvbox; print(mcp_tvbox.__version__)"
```

---

## Receiver not reachable

### "OpenWebif unter ... nicht erreichbar"

1. Check if the receiver is reachable on the LAN:

   ```bash
   curl -i http://192.168.1.100/web/about
   ```

2. Check `ENIGMA2_URL` (correct IP, no trailing slash).

3. Check firewall: allow port 80 (or 443) to the receiver.

4. Check retry behaviour: `ENIGMA2_RETRY_COUNT`, `ENIGMA2_RETRY_DELAY`.

---

## HTTP errors

### "OpenWebif HTTP 401"

Authentication required. Set `ENIGMA2_USER` and `ENIGMA2_PASSWORD`.

### "OpenWebif HTTP 403/404"

Endpoint not available or wrong URL. Check OpenWebif version and URL.

---

## Tools do not work

### "OpenWebif response was not valid XML"

1. Check OpenWebif version (tested with OpenWebif 1.4.2).
2. Check receiver log.
3. Test endpoint manually: `curl http://192.168.1.100/web/getcurrent`

### "Deleting recordings is disabled"

Set `TVBOX_ENABLE_DELETE_RECORDING=1`:

```bash
export TVBOX_ENABLE_DELETE_RECORDING=1
python -m mcp_tvbox
```

### "Recording not found"

Filename must be exactly from `list_recordings` and inside `ENIGMA2_MOVIE_DIR`.

---

## MCP client cannot connect

### "Connection refused"

1. Server running? `python -m mcp_tvbox`
2. Port allowed? Check firewall.
3. URL correct? `http://<SERVER-IP>:8765/mcp`

### "403 Forbidden"

Host header not in `MCP_ALLOWED_HOSTS`. Add:

```bash
export MCP_ALLOWED_HOSTS="192.168.1.109:8765,localhost:8765,127.0.0.1:8765,my-host:8765"
```

---

## Check logs

```bash
export MCP_LOG_LEVEL=DEBUG
export MCP_LOG_FILE=/tmp/mcp_tvbox.log
python -m mcp_tvbox
tail -f /tmp/mcp_tvbox.log
```

---

## Run tests

```bash
pytest tests/ -v
```

All 84 tests should pass.