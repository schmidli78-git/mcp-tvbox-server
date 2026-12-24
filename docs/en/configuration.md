# Configuration (English)

All configuration is done via environment variables. The server does not load a `.env` file automatically.

## Receiver connection

| Variable | Default | Description |
|----------|---------|-------------|
| `ENIGMA2_URL` | `http://192.168.1.50` | OpenWebif base URL. Trailing slash is removed. |
| `ENIGMA2_USER` | *(empty)* | Username for Basic Auth. Empty = no authentication. |
| `ENIGMA2_PASSWORD` | *(empty)* | Password for Basic Auth. |
| `ENIGMA2_TIMEOUT` | `12` | HTTP read/write timeout in seconds. |
| `ENIGMA2_CONNECT_TIMEOUT` | `5` | Connection timeout in seconds. |
| `ENIGMA2_RETRY_COUNT` | `3` | Number of connection attempts (minimum 1). Only for connection errors, not HTTP errors. |
| `ENIGMA2_RETRY_DELAY` | `1.0` | Base delay between attempts in seconds. Exponential behaviour: `DELAY * attempt`. |
| `ENIGMA2_MOVIE_DIR` | `/media/hdd/movie` | Recording directory. Recordings outside this directory are rejected. |

## MCP server

| Variable | Default | Description |
|----------|---------|-------------|
| `MCP_HOST` | `0.0.0.0` | Bind address. |
| `MCP_PORT` | `8765` | Port. |
| `MCP_PATH` | `/mcp` | Streamable HTTP path. |
| `MCP_ALLOWED_HOSTS` | `localhost:8765,127.0.0.1:8765` | Comma-separated allowed Host header values (DNS rebinding protection). **Important:** For access from Home Assistant or other LAN devices, the address **including port** must be listed, e.g. `localhost:8765,127.0.0.1:8765,192.168.1.249:8765`. A DNS name (e.g. `kodi.local:8765`) also works. |
| `MCP_LOG_LEVEL` | `INFO` | Log level (DEBUG, INFO, WARNING, ERROR). |
| `MCP_LOG_FILE` | *(empty)* | Optional log file. |

## Security

| Variable | Default | Description |
|----------|---------|-------------|
| `TVBOX_ENABLE_DELETE_RECORDING` | `0` | Explicit opt-in for `delete_recording` and `delete_recording_by_title`. Accepted values: `1`, `true`, `yes` (case-insensitive). Any other value = disabled. |

## Examples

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

## Notes

- Credentials are never logged.
- All tools are directly visible in `tools/list` and immediately callable.