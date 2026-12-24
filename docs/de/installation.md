# Installation (Deutsch)

## Voraussetzungen

- Python 3.10 oder neuer
- Enigma2-Receiver (VU+, OpenATV, ...) mit aktiviertem OpenWebif im selben LAN
- Linux, macOS oder Windows mit Python-Unterstützung

## Installation aus dem ZIP

```bash
unzip mcp-tvbox-server.zip
cd mcp-tvbox-server
python -m venv .venv
source .venv/bin/activate
pip install .
```

## Entwicklungsinstallation

```bash
pip install -e ".[dev]"
```

Installiert zusätzlich `pytest` für die Testsuite.

## Start

```bash
python -m mcp_tvbox
```

Der Server lauscht standardmäßig auf `0.0.0.0:8765` unter dem Pfad `/mcp`.

## OpenWebif aktivieren

1. Auf dem Receiver: *Menü → Setup → OpenWebif* aktivieren, oder das OpenWebif-Webinterface nutzen.
2. Von der Server-Maschine aus testen:

   ```bash
   curl -i http://192.168.1.100/web/about
   ```

3. Bei aktivierter Authentifizierung `ENIGMA2_USER` und `ENIGMA2_PASSWORD` setzen.

## Konfiguration

Konfiguration erfolgt über Umgebungsvariablen. Vorlage: `.env.example`.

Wichtig: Der Server lädt `.env` **nicht automatisch**. Entweder Umgebungsvariablen direkt setzen oder `.env` mit einem eigenen Loader exportieren.

## Tests ausführen

```bash
pytest tests/ -v
```

## systemd-Service (Dauerbetrieb)

Für den Dauerbetrieb als systemd-Service:

```bash
# Service-Datei installieren
sudo cp mcp-tvbox-server.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable mcp-tvbox-server
sudo systemctl start mcp-tvbox-server
```

Die Beispiel-Datei `mcp-tvbox-server.service` setzt:
- `User=mcp`, `Group=mcp` (dedizierter Benutzer)
- `WorkingDirectory=/opt/mcp-tvbox-server`
- Umgebungsvariablen für Receiver und MCP-Server
- Security-Hardening (`NoNewPrivileges`, `ProtectSystem=strict`, etc.)

Anpassen: `ENIGMA2_URL`, `MCP_ALLOWED_HOSTS`, `WorkingDirectory`, `User`/`Group`.

## Netzwerk-Sicherheit

- Port 8765 nur im vertrauenswürdigen LAN freigeben (Firewall).
- Kein Port-Forwarding ins Internet.
- OpenWebif ebenfalls nur im LAN belassen.
- Für Zugriff über Netzwerkgrenzen ein gesichertes VPN oder einen Reverse-Proxy mit Authentifizierung verwenden.