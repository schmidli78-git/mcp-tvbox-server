# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Modular package structure (`src/mcp_tvbox/`)
- Tool modules: channels, epg, timers, recordings, remote, receiver
- Helper modules: xml, formatting, validation
- Configuration module with environment variable support
- HTTP client with retry logic and error handling
- FastMCP server with transport security
- Tool registry with direct registration
- Entry point: `python -m mcp_tvbox`
- Comprehensive test suite (84 tests)
- GitHub Actions workflow for automated tests
- `.env.example` for configuration
- `.gitignore` for version control
- `pyproject.toml` for package installation
- `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`

### Changed
- Removed visibility logic (DIRECT/SEARCHABLE/DISABLED tools)
- Removed `search_tools` and `execute_tool` infrastructure tools
- All 25 tools are now directly registered and visible in `tools/list`
- Delete recording opt-in check moved to tool functions

### Removed
- `TVBoxFastMCP` subclass (replaced by regular `FastMCP`)
- `TOOL_REGISTRY` and `ToolDefinition` dataclass
- `tvbox_tool` decorator
- `DIRECT_TOOLS` and `DISABLED_TOOLS` configuration
- `search_tools` and `execute_tool` functions

### Deprecated
- `TVBOX_DIRECT_TOOLS` environment variable (ignored)
- `TVBOX_DISABLED_TOOLS` environment variable (ignored)

## [0.1.0] - 2026-12-24

### Added
- Initial modular structure
- 25 MCP tools for Enigma2 receivers (channels, EPG, timers, recordings, remote control)
- Streamable HTTP transport with DNS rebinding protection
- Recording delete opt-in (disabled by default)
- Comprehensive test suite (83 tests)
- Documentation in German and English
- systemd service example
- GitHub Actions CI workflow

---

[Unreleased]: https://github.com/schmidli78-git/mcp-tvbox-server/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/schmidli78-git/mcp-tvbox-server/releases/tag/v0.1.0