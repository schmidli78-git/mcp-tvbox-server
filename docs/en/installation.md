# Installation (English)

## Requirements

- Python 3.10 or newer
- An Enigma2 receiver (VU+, OpenATV, ...) with OpenWebif enabled on the same LAN
- Linux, macOS or Windows with Python support

## Installation from the ZIP

```bash
unzip mcp-tvbox-server.zip
cd mcp-tvbox-server
python -m venv .venv
source .venv/bin/activate
pip install .
```

## Development installation

```bash
pip install -e ".[dev]"
```

This additionally installs `pytest` for the test suite.

## Start

```bash
python -m mcp_tvbox
```

The server listens on `0.0.0.0:8765` at path `/mcp` by default.

## Enable OpenWebif

1. On the receiver: enable *Menu → Setup → OpenWebif*, or use the OpenWebif web interface.
2. Test from the server machine:

   ```bash
   curl -i http://192.168.1.100/web/about
   ```

3. If authentication is enabled, set `ENIGMA2_USER` and `ENIGMA2_PASSWORD`.

## Configuration

Configuration is done via environment variables. Template: `.env.example`.

Important: The server does **not** load `.env` automatically. Either set environment variables directly or export `.env` with your own loader.

## Run tests

```bash
pytest tests/ -v
```

## systemd service (continuous operation)

For continuous operation as a systemd service:

```bash
# Install service file
sudo cp mcp-tvbox-server.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable mcp-tvbox-server
sudo systemctl start mcp-tvbox-server
```

The example file `mcp-tvbox-server.service` sets:
- `User=mcp`, `Group=mcp` (dedicated user)
- `WorkingDirectory=/opt/mcp-tvbox-server`
- Environment variables for receiver and MCP server
- Security hardening (`NoNewPrivileges`, `ProtectSystem=strict`, etc.)

Adjust: `ENIGMA2_URL`, `MCP_ALLOWED_HOSTS`, `WorkingDirectory`, `User`/`Group`.

## Network security

- Keep port 8765 restricted to your trusted LAN (firewall).
- No port forwarding to the internet.
- Keep OpenWebif LAN-only as well.
- For access across networks, use a properly secured VPN or a reverse proxy with authentication.