# Screener

Windows desktop app that captures screenshots, sends them to a vision-capable LLM,
and pushes concise answers to your phone via ntfy.

> **Status:** early development. Milestone 2 (desktop foundation) is complete, and Milestone 3
> (screenshot capture) is next.

## Development

Requires [uv](https://docs.astral.sh/uv/). uv installs the project's Python version (3.13) automatically.

```powershell
uv sync              # create .venv and install dependencies from uv.lock
uv run screener      # run the application
uv run pytest        # run tests
uv run ruff check    # lint
uv run ruff format   # format code
uv run mypy          # type-check
```
