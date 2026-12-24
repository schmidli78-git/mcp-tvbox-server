# Contributing to mcp-tvbox-server

Thank you for your interest in contributing!

## How to Contribute

1. **Fork the repository**
2. **Create a feature branch** (`git checkout -b feature/amazing-feature`)
3. **Commit your changes** (`git commit -m 'Add some amazing feature'`)
4. **Push to the branch** (`git push origin feature/amazing-feature`)
5. **Open a Pull Request**

## Development Setup

```bash
# Clone the repository
git clone https://github.com/schmidli78-git/mcp-tvbox-server.git
cd mcp-tvbox-server

# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install in editable mode with dev dependencies
pip install -e ".[dev]"
pip install ruff

# Run tests
pytest tests/ -v

# Run linting
ruff check src/
```

## Code Style

- Follow PEP 8
- Use type hints
- Write docstrings for all public functions
- Keep functions focused and small
- Avoid unnecessary complexity

## Testing

- Write tests for all new features
- Ensure all tests pass before submitting
- Aim for high test coverage
- Use pytest fixtures for common setup

## Commit Messages

- Use clear, descriptive commit messages
- Reference issues when applicable
- Keep commits focused on single changes

## License

By contributing, you agree that your contributions will be licensed under the project's license.