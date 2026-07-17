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

## Prerequisites (Windows)

1. **uv** (Python project/dependency manager) — https://docs.astral.sh/uv/getting-started/installation/:
   ```powershell
   winget install --id=astral-sh.uv -e
   ```
2. **Ollama** (local embedding model runtime) — https://ollama.com/download/windows. The
   installer runs Ollama as a background app that starts automatically, so there's no
   `brew services start` equivalent needed - just then pull the model:
   ```powershell
   ollama pull nomic-embed-text
   ```
3. **Claude Desktop** — installed and signed in: https://claude.ai/download

## Setup

```sh
cd Obsidian-AI
uv sync                 # installs Python 3.12 + all dependencies into a project-local venv
cp .env.example .env     # then edit .env: set VAULT_PATH to your real vault path
```

`VAULT_PATH` accepts a native path on either OS (e.g. `/Users/you/ObsidianVault` on
macOS, `C:\Obsidian\Personal` on Windows) - each checkout has its own `.env` and its own
`data/` folder (both gitignored), so a Mac checkout and a Windows checkout pointed at
different vaults never share state, even if they share this same repo's history.

## Running a one-shot reindex (manual, before wiring up Claude Desktop)

```sh
uv run python scripts/reindex.py
```

## Wiring into Claude Desktop

**macOS** — add to `~/Library/Application Support/Claude/claude_desktop_config.json`:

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

**Windows** — the config file's location depends on how Claude Desktop was installed:

- **Microsoft Store build**: Store/MSIX apps have `%APPDATA%` silently redirected to a
  per-package folder, so the traditional path below doesn't exist and won't be read.
  Find the real path with:
  ```powershell
  $pkg = (Get-AppxPackage | Where-Object Name -like "*Claude*").PackageFamilyName
  "$env:LOCALAPPDATA\Packages\$pkg\LocalCache\Roaming\Claude\claude_desktop_config.json"
  ```
- **Direct installer build**: `%APPDATA%\Claude\claude_desktop_config.json`.

If unsure which you have, `Get-AppxPackage | Where-Object Name -like "*Claude*"`
returning a result means it's the Store build.

Add this to whichever file is the right one (merge `mcpServers` in if the key already
exists - other entries may already be there):

```json
{
  "mcpServers": {
    "obsidian-ai": {
      "command": "C:\\Users\\Robin\\.local\\bin\\uv.exe",
      "args": ["run", "--directory", "C:\\Projects\\Obsidian-AI", "obsidian-ai-server"],
      "env": {}
    }
  }
}
```

Find your `uv.exe` path with `(Get-Command uv).Source` in PowerShell if it's not there.

**Fully quit Claude Desktop before editing this file** - not just close the window,
check the system tray / Task Manager - the running app periodically rewrites its own
config and can silently clobber a manual edit if it's still open. Then relaunch it
afterward.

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
