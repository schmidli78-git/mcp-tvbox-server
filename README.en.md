# MCP Server TV-Box

MCP server for Enigma2 receivers (VU+, OpenATV, OpenWebif). The server talks to the receiver via OpenWebif and exposes its functions as MCP tools – for example for Home Assistant or other MCP clients.

**Systemd service:** [mcp-tvbox-server.service](mcp-tvbox-server.service) (example for continuous operation)

**Transport:** Streamable HTTP (stateless)  
**Documentation language:** English (complete) · [Deutsch](README.md)

---

## Features

25 MCP tools in six areas:

| Area | Tools |
|------|-------|
| Receiver | `check_receiver_connection`, `get_current_channel_and_program`, `set_standby` |
| Channels | `list_bouquets`, `list_channels`, `switch_channel`, `switch_to_channel_by_name` |
| EPG | `get_epg_for_service`, `search_epg`, `watch_now` |
| Timers | `list_timers`, `create_timer_by_event`, `create_timer_by_name`, `delete_timer`, `delete_timer_by_name` |
| Recordings | `list_recordings`, `play_recording`, `play_last_recording`, `play_recording_by_title`, `delete_recording`, `delete_recording_by_title` |
| Remote control | `press_remote_key`, `volume_up`, `volume_down`, `toggle_mute` |

All tools are directly visible in `tools/list` and immediately callable.

**Security default:** Deleting recordings is **disabled by default** and must be explicitly enabled (see [Configuration](docs/en/configuration.md)).

---

## Requirements

- Python 3.10 or newer
- An Enigma2 receiver with OpenWebif enabled on the same LAN
- Dependencies: `mcp[cli]>=1.28,<2`, `httpx>=0.27,<1`

---

## Installation

```bash
unzip mcp-tvbox-server.zip
cd mcp-tvbox-server
python -m venv .venv
source .venv/bin/activate
pip install .
```

Development installation:

```bash
pip install -e ".[dev]"
```

Full guide: [docs/en/installation.md](docs/en/installation.md)

---

## Quick Start

1. **Enable OpenWebif** – on the receiver under *Menu → Setup → OpenWebif* or via its web interface. Test from the server machine:

   ```bash
   curl -i http://192.168.1.50/web/about
   ```

2. **Configure** – set environment variables or use `.env.example` as a template:

   ```bash
   export ENIGMA2_URL="http://192.168.1.50"
   ```

3. **Start:**

   ```bash
   python -m mcp_tvbox
   ```

   The server listens on `0.0.0.0:8765` at path `/mcp` by default.

---

## Configuration

All configuration is done via environment variables. Key variables:

| Variable | Default | Description |
|----------|---------|-------------|
| `ENIGMA2_URL` | `http://192.168.1.50` | OpenWebif base URL of the receiver |
| `ENIGMA2_USER` / `ENIGMA2_PASSWORD` | *(empty)* | Optional OpenWebif credentials |
| `ENIGMA2_MOVIE_DIR` | `/media/hdd/movie` | Recording directory |
| `ENIGMA2_TIMEOUT` | `12` | HTTP read/write timeout (s) |
| `ENIGMA2_CONNECT_TIMEOUT` | `5` | Connection timeout (s) |
| `ENIGMA2_RETRY_COUNT` | `3` | Number of connection attempts |
| `ENIGMA2_RETRY_DELAY` | `1.0` | Delay between attempts (s) |
| `MCP_HOST` | `0.0.0.0` | Bind address |
| `MCP_PORT` | `8765` | Port |
| `MCP_PATH` | `/mcp` | Streamable HTTP path |
| `MCP_ALLOWED_HOSTS` | `localhost:8765,127.0.0.1:8765` | Allowed Host headers (DNS rebinding protection). **Important:** For access from Home Assistant or other LAN devices, the address **including port** must be listed, e.g. `localhost:8765,127.0.0.1:8765,192.168.1.249:8765`. A DNS name (e.g. `kodi.local:8765`) also works. |
| `MCP_LOG_LEVEL` | `INFO` | Log level |
| `MCP_LOG_FILE` | *(empty)* | Optional log file |
| `TVBOX_ENABLE_DELETE_RECORDING` | `0` | Explicit opt-in for `delete_recording` / `delete_recording_by_title` |

Full reference: [docs/en/configuration.md](docs/en/configuration.md)

---

## MCP Integration

In an MCP client that supports Streamable HTTP (e.g. Home Assistant), use the following URL – with the IP address of the **server machine**, not the receiver:

```
http://<IP-OF-THE-SERVER-MACHINE>:8765/mcp
```

---

## Security

- **DNS rebinding protection** is enabled; only `MCP_ALLOWED_HOSTS` is accepted. By default only `localhost:8765` and `127.0.0.1:8765` are allowed – access from other LAN devices (e.g. Home Assistant) is blocked until the server address is added to `MCP_ALLOWED_HOSTS`.
- **Deleting recordings** is disabled by default (`TVBOX_ENABLE_DELETE_RECORDING=0`). The opt-in is checked directly inside the delete function and cannot be bypassed.
- **Path validation:** recordings must be inside `ENIGMA2_MOVIE_DIR`.
- **No passwords in logs.**
- The server has **no MCP authentication of its own**. Keep port 8765 restricted to your trusted LAN (firewall); never port-forward it to the internet.

Details: [SECURITY.md](SECURITY.md) · [docs/en/troubleshooting.md](docs/en/troubleshooting.md)

---

## Tool Documentation

Full reference of all tools with parameters, types, required parameters, example calls, return formats and error cases:

[docs/en/tools.md](docs/en/tools.md)

---

## Troubleshooting

[docs/en/troubleshooting.md](docs/en/troubleshooting.md)

---

## License

This project is licensed under the **MIT License** – see [LICENSE](LICENSE).