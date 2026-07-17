# Obsidian AI

An MCP server that gives Claude Desktop semantic search, note creation, and (confirmed)
note editing over your Obsidian vault. Everything except the chat model itself
(Claude, in Anthropic's cloud) runs locally: indexing, embeddings, and storage.

See `/Users/robin/.claude/plans/calm-toasting-sundae.md` for the full architecture and
design rationale.

## Prerequisites (macOS)

1. **Homebrew** — https://brew.sh, if not already installed.
2. **uv** (Python project/dependency manager):
   ```sh
   brew install uv
   ```
3. **Ollama** (local embedding model runtime):
   ```sh
   brew install ollama
   brew services start ollama
   ollama pull nomic-embed-text
   ```
4. **Claude Desktop** — installed and signed in: https://claude.ai/download

## Setup

```sh
cd Obsidian-AI
uv sync                 # installs Python 3.12 + all dependencies into a project-local venv
cp .env.example .env     # then edit .env: set VAULT_PATH to your real vault path
```

## Running a one-shot reindex (manual, before wiring up Claude Desktop)

```sh
uv run python scripts/reindex.py
```

## Wiring into Claude Desktop

Add to `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "obsidian-ai": {
      "command": "/opt/homebrew/bin/uv",
      "args": ["run", "--directory", "/Users/robin/Documents/Projects/Obsidian-AI", "obsidian-ai-server"],
      "env": {}
    }
  }
}
```

Restart Claude Desktop afterward.

## Development

```sh
uv run pytest            # unit + integration tests (no live Ollama required)
uv run ruff check .
uv run ruff format .
uv run mypy src
```

Logs go to stderr and to `LOG_FILE_PATH` (see `.env.example`) - by default
`./data/server.log`, but safe to point inside the vault itself (e.g.
`VAULT_PATH/_logs/server.log`) if you'd rather read it there: `.log` files are never
treated as indexable content, so this doesn't affect search or the watcher.

### Pre-commit hooks

One-time setup (already done in this checkout, but needed again after a fresh clone):

```sh
uv run pre-commit install
```

This runs `ruff check`, `ruff format`, and `mypy` on every commit. To run it manually
against everything without committing:

```sh
uv run pre-commit run --all-files
```
