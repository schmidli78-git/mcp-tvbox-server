# Security Policy

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 0.1.x   | :white_check_mark: |

## Reporting a Vulnerability

If you discover a security vulnerability, please report it privately.

**Do not** open a public issue.

Instead, email the maintainers directly or use GitHub's private vulnerability reporting feature.

## Security Features

### Delete Recording Protection

The `delete_recording` and `delete_recording_by_title` tools are **disabled by default**. To enable them, set:

```bash
TVBOX_ENABLE_DELETE_RECORDING=1
```

This prevents accidental deletion of recordings.

### Network Security

- The server listens on all interfaces by default (`MCP_HOST=0.0.0.0`)
- Use a firewall to restrict access to trusted networks
- Do not expose the server to the internet without proper authentication
- DNS rebinding protection is enabled by default

### Authentication

- OpenWebif authentication is optional (Basic Auth)
- Set `ENIGMA2_USER` and `ENIGMA2_PASSWORD` if your receiver requires authentication
- Credentials are never logged

### Input Validation

- All tool inputs are validated
- File paths are restricted to the configured movie directory
- Remote control keys are validated against a whitelist

## Best Practices

1. **Keep the server on a trusted LAN**
2. **Use a firewall to restrict access**
3. **Enable delete recording only when needed**
4. **Use strong passwords for OpenWebif**
5. **Monitor logs for unusual activity**
6. **Keep dependencies updated**

## Known Limitations

- No built-in rate limiting
- No TLS support for OpenWebif connections
- No bearer token authentication for MCP
- Credentials are stored in environment variables (not encrypted)