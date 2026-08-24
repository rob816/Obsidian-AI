# Obsidian AI

An MCP server that gives Claude Desktop semantic search, note creation, and note
editing (edits and deletes ask for your confirmation first) over your Obsidian vault.
Everything except the chat model itself (Claude, in Anthropic's cloud) runs locally:
indexing, embeddings, and storage never leave your machine.

## How it works

- A background indexer reads every note (and any PDFs with real text in them) in your
  vault and turns it into embeddings - number-lists that capture what a chunk of text
  *means*, not just which words it uses - stored locally in a small vector database
  (LanceDB). Embeddings are generated locally by Ollama; nothing about your notes is
  sent anywhere to build the index.
- Claude Desktop talks to this indexed vault through seven narrow, named tools:
  `search_notes`, `read_note`, `list_notes`, `create_note`, `get_status` (read-only,
  always freely allowed), plus `update_note` and `move_to_trash`, which ask for your
  confirmation before changing or removing anything that already exists. There is no tool that permanently deletes anything -
  `move_to_trash` only moves content into Obsidian's own `.trash/` folder, recoverable
  exactly like a normal Obsidian delete.
- A file watcher keeps the index in sync automatically while the server runs, and a
  full reconciliation pass catches up on any changes made while it wasn't running.
- At startup the server also lists the vault's files into `read_note`'s tool
  description, so Claude already knows what the vault contains and can open a note
  directly instead of searching for it first. See "The vault map" below.

## A note on token cost

Everything this server sends occupies room in the conversation, so the tool surface is
kept deliberately lean. Two decisions are worth knowing about if you're reading the code
and wondering why it looks the way it does.

**Tools declare `structured_output=False`.** MCP lets a tool return a typed
`structuredContent` payload alongside the human-readable `content` block, and FastMCP
sends *both* - the same data twice - plus a JSON Schema for it in every tool listing.
Claude Desktop reads the `content` block and ignores `structuredContent` entirely
(measured with a probe server whose two copies carried different marker strings; only the
`content` one ever came back). Turning it off removed roughly 2,000 tokens per
conversation and about half of every tool result, with nothing lost. The cost is that
this server is less strongly typed for other MCP clients, which is a deliberate trade:
`content` is valid MCP and Claude Desktop is what this is built for.

**`search_notes` returns fewer fields than the index holds.** Results carry the path,
matching text, heading trail, wikilinks and a rounded score. Things derivable from the
path (whether it's a memory note, whether it's a PDF) or not actionable (chunk index)
aren't sent, since each costs tokens once per result. The index itself still stores all
of it.

## Prerequisites

You'll need all of the following before setup. None of it requires prior experience
with Python or MCP servers.

1. **[Obsidian](https://obsidian.md)** - installed, with a vault you want Claude to
   have access to.
2. **[Claude Desktop](https://claude.ai/download)** - installed and signed in.
3. **Git** - to download this project's code.
   - macOS: `git --version` (installed already on most Macs, or it will prompt to
     install Xcode Command Line Tools).
   - Windows: https://git-scm.com/downloads/win, or `winget install --id Git.Git -e`.
4. **uv** (Python project/dependency manager) - this also takes care of installing the
   right Python version, so you don't need Python installed separately.
   - macOS: `brew install uv` (install [Homebrew](https://brew.sh) first if you don't
     have it).
   - Windows: `winget install --id=astral-sh.uv -e`.
5. **Ollama** (runs the local embedding model):
   - macOS:
     ```sh
     brew install ollama
     brew services start ollama
     ollama pull nomic-embed-text
     ```
   - Windows - install from https://ollama.com/download/windows (it starts
     automatically in the background afterward, no extra step needed), then:
     ```powershell
     ollama pull nomic-embed-text
     ```

## Get the code

```sh
git clone https://github.com/rob816/Obsidian-AI.git
cd Obsidian-AI
```

(Or download and unzip it from GitHub's "Code" → "Download ZIP" button if you'd rather
not use git directly.)

## Setup

```sh
uv sync                 # installs Python 3.12 + all dependencies into a project-local venv
cp .env.example .env     # then edit .env: set VAULT_PATH to your real vault path
```

`VAULT_PATH` accepts a native path on either OS (e.g. `/Users/you/ObsidianVault` on
macOS, `C:\Users\you\ObsidianVault` on Windows). Each checkout has its own `.env` and
its own `data/` folder (both gitignored), so if you run this on more than one machine
against different vaults, they never share state, even if they share this same repo's
history.

## Running a one-shot reindex (manual, before wiring up Claude Desktop)

```sh
uv run python scripts/reindex.py
```

This does the first full pass over your vault so search works right away the first
time Claude Desktop connects, instead of waiting on the server's own startup
reconciliation.

## Wiring into Claude Desktop

**macOS** — add to `~/Library/Application Support/Claude/claude_desktop_config.json`
(merge the `mcpServers` key in if the file already has other entries):

```json
{
  "mcpServers": {
    "obsidian-ai": {
      "command": "/absolute/path/to/uv",
      "args": ["run", "--directory", "/absolute/path/to/Obsidian-AI", "obsidian-ai-server"],
      "env": {}
    }
  }
}
```

Find your `uv` path with `which uv` in Terminal (typically `/opt/homebrew/bin/uv` on
Apple Silicon, `/usr/local/bin/uv` on Intel), and use the full path to wherever you
cloned this project for `--directory`.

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
      "command": "C:\\absolute\\path\\to\\uv.exe",
      "args": ["run", "--directory", "C:\\absolute\\path\\to\\Obsidian-AI", "obsidian-ai-server"],
      "env": {}
    }
  }
}
```

Find your `uv.exe` path with `(Get-Command uv).Source` in PowerShell, and use the full
path to wherever you cloned this project for `--directory`.

**Fully quit Claude Desktop before editing either config file** - not just close the
window, check the system tray / Task Manager (Windows) or the menu bar (macOS) - the
running app periodically rewrites its own config and can silently clobber a manual
edit if it's still open. Then relaunch it afterward.

## Verifying it worked

Start a new chat in Claude Desktop and try asking something that requires looking at
your vault, e.g. "search my notes for [something you know is in there]" or "what's
the status of the Obsidian AI connection?" (which calls `get_status` and reports
whether Ollama is reachable, whether the watcher is running, and how many notes are
indexed). If Claude responds with real content from your vault, it's wired up
correctly. The first time you ask it to change or delete something, you'll see a
confirmation prompt before it happens - that's expected, not an error.

## The vault map

Asking "explain note X" used to cost three round trips: search the index, read the note
that came back, then answer. The server now lists every note and PDF path into
`read_note`'s tool description at startup, so Claude can go straight to reading. Measured
on a 76-file vault, that took a typical lookup from ~2,086 tokens of tool output down to
~802, and removed one round trip worth about two seconds.

It lives in a *tool description* for an unobvious reason. MCP has a field designed for
exactly this - `instructions`, sent in the server's initialize response - and Claude
Desktop ignores it. Resources aren't automatically loaded either; they have to be
attached by hand per chat. Tool descriptions are the only thing that reliably reaches
the model before its first tool call, so that is where the map goes. (Verified against
Claude Desktop 1.34493.1 in August 2026 with a canary-string probe server. If a future
version starts honouring `instructions`, that would be a better home - it's worth
re-testing occasionally.)

The map costs roughly 770 tokens of context in every chat, whether or not you ask about
the vault. That's the trade: a small fixed cost against a much larger per-lookup one,
which pays off after a single lookup and keeps paying on every lookup after that. Set
`VAULT_MAP_ENABLED=false` if you'd rather not.

It stays current on its own. Claude Desktop starts a separate server process for each
chat, so the map is rebuilt from disk every time you open one - a note you add now shows
up in your next chat with no reindex or restart. The one gap is a note created *during* a
chat, which won't appear in that chat's already-loaded map; `list_notes` still finds it.

Past `VAULT_MAP_MAX_PATHS` files (default 300), the map switches to folder names and
counts rather than listing every path, so a large vault can't quietly push an enormous
list into every conversation.

## Running multiple vaults

Each server instance only handles one vault - `VAULT_PATH` in `.env` takes a single
path. So a second (or third, ...) vault means a second full checkout, not a second
config inside one:

```sh
git clone https://github.com/rob816/Obsidian-AI.git Obsidian-AI-<Name>
cd Obsidian-AI-<Name>
uv sync
cp .env.example .env     # set VAULT_PATH to this vault's path
uv run python scripts/reindex.py
```

(Clone directly with the name you want, rather than cloning then renaming - renaming
a checkout in place can fail with a permissions/"in use" error if an IDE has any file
in it open or indexed, even with no Obsidian-AI process running.)

Then add another entry to `claude_desktop_config.json`'s `mcpServers` (same file, same
"fully quit Claude Desktop first" rule as above) under its own name:

```json
{
  "mcpServers": {
    "obsidian-ai-personal": { "...": "first vault's checkout" },
    "obsidian-ai-work": { "...": "second vault's checkout" }
  }
}
```

Claude Desktop connects to every configured server at once, so a single chat can
address multiple vaults by name ("do X in the work vault, then Y in the personal
vault") - name each entry after its vault so both you and Claude can tell them apart.
Ollama is shared automatically; it's one background service, not tied to any
particular vault or checkout.

**Using this across more than one machine:** each checkout's `.env`/`data/` stay
gitignored and local to that machine (see "Setup" above) - `git pull` only ever moves
code changes, never vault paths or index state. Getting a vault's *content* onto a
second machine is a separate concern from this project entirely; any sync tool works
as long as it keeps real local files on disk rather than on-demand cloud placeholders
(`VaultService` needs direct filesystem access) and keeps running in the background
independent of whether Obsidian itself is open - ruling out Obsidian plugins, whose
code only runs while Obsidian is.

### Syncing vaults via Google Drive for Desktop

This is the setup actually used to sync vaults across machines for this project - a
concrete instance of the requirement above.

1. Install [Google Drive for Desktop](https://www.google.com/drive/download/) on
   every machine, and set it to **Mirror files**, not **Stream files** (gear icon →
   Settings → Preferences → check the folder mode). Mirror keeps real local files on
   disk at all times; Stream serves on-demand cloud placeholders, which breaks direct
   filesystem access.
2. **Verify the real local mirror root before moving anything into it - don't trust a
   drive letter or a typical-looking path.** A stale Drive install can leave a
   drive letter mounted (Windows) or a plausible-looking folder that isn't actually
   the live Mirror-mode root. Confirm by checking a candidate folder actually holds
   real synced content, not a placeholder:
   - Windows: `fsutil reparsepoint query "<path>"` should say *"is not a reparse
     point"* for real Mirror content (a Stream placeholder or stale mount often is
     one), and the folder should show real files with real sizes, not zero-byte
     entries.
   - macOS: typically
     `~/Library/CloudStorage/GoogleDrive-<your email>/My Drive/`, but confirm by
     reading a known file's real content, not just that the path exists.
3. Inside the verified root, create `Obsidian Vaults/<VaultName>/`. Fully quit
   Obsidian and Claude Desktop, then move (not copy) the vault's real folder there.
   Re-point Obsidian at the new location, and point that checkout's `VAULT_PATH` at
   it too.
4. That's it for sync itself - Drive picks up every change automatically, in the
   background, whether or not Obsidian is open. To add the same vault on another
   machine, wait for `Obsidian Vaults/<VaultName>/` to sync down there, then open it
   in Obsidian and set up a checkout pointing `VAULT_PATH` at that machine's copy of
   the same folder.
5. `get_status` reports best-effort sync confirmation per vault (`drive_sync:
   {synced_count, pending_count, ...}`) by reading Drive's own local sync-state
   database - useful for confirming a change actually reached the cloud before
   switching devices. This is unofficial (Drive exposes no real API for it) and can
   go stale after a Drive update; set `DRIVE_SYNC_STATUS_ENABLED=false` in `.env` if
   it ever misbehaves.
6. Known gotcha: this project's conflict-copy detection only recognizes
   Nextcloud-style `"(conflicted copy"` filenames, not Google Drive's own naming - if
   the same file gets edited on two devices before they sync with each other, the
   resulting duplicate won't be specially flagged, just indexed as an ordinary note.
   Only matters if you actually hit that race; letting each device sync before
   editing on another avoids it entirely.
7. To read a vault's logs from any device, give each machine's checkout a **distinct**
   `LOG_FILE_PATH` inside the vault's `_logs/` folder (e.g.
   `VAULT_PATH/_logs/server-windows.log`, `VAULT_PATH/_logs/server-mac.log`) rather
   than pointing every machine at the same filename. Distinct filenames mean no two
   processes ever write the same file, so there's no conflict-copy risk - and since
   they all live inside the synced vault, any device can read any machine's log.
   (Pointing multiple machines' `LOG_FILE_PATH` at one shared filename works too, but
   risks Drive conflict-copying it if both happen to write at nearly the same
   moment - harmless since logs aren't load-bearing, but avoidable for free.)

### Syncing vaults via iCloud Drive

iCloud Drive also satisfies the requirement above. It's **macOS only** here - iCloud
for Windows serves placeholder files rather than mirroring real ones. And iCloud's
default "Optimize Mac Storage" evicts files to on-demand placeholders to reclaim disk -
exactly what breaks direct filesystem access - so you have to turn it off.

1. On **every** Mac, turn off placeholder eviction: **System Settings → [your name] →
   iCloud → iCloud Drive**, and turn **off "Optimize Mac Storage"** (older macOS:
   iCloud Drive → Options…). Left on, iCloud is free to replace any note with a
   zero-byte `.icloud` stub whenever it wants the space back, and `VaultService` then
   sees the stub instead of your note.
2. The real local iCloud Drive root is
   `~/Library/Mobile Documents/com~apple~CloudDocs/`. Inside it, create
   `Obsidian Vaults/<VaultName>/`. Fully quit Obsidian and Claude Desktop, then move
   (not copy) the vault's real folder there. Re-point Obsidian at the new location, and
   point that checkout's `VAULT_PATH` at it too.
3. **Verify there are no evicted placeholders before trusting it** - a placeholder is a
   hidden `.<name>.icloud` stub standing in for a file that isn't really on disk.
   Anything found means that content is not local:
   ```sh
   find "<vault path>" -name "*.icloud"     # should print nothing
   brctl download "<vault path>"            # force-download the whole tree if it doesn't
   ```
   `brctl download` pulls everything back to real local files; with eviction off from
   step 1, it then stays that way.
4. That's it for sync itself - iCloud picks up every change in the background, whether
   or not Obsidian is open. To add the same vault on another Mac, wait for
   `Obsidian Vaults/<VaultName>/` to sync down there (again with "Optimize Mac Storage"
   off), then open it in Obsidian and set up a checkout pointing `VAULT_PATH` at that
   Mac's copy of the same folder.
5. The same two footnotes as the Drive section apply: conflict-copy detection only
   recognizes Nextcloud-style `"(conflicted copy"` names, not iCloud's, so a
   simultaneous two-device edit yields an ordinary-looking duplicate rather than a
   flagged one (let each Mac sync before editing on another to avoid it); and give each
   machine a **distinct** `LOG_FILE_PATH` under the vault's `_logs/` folder so no two
   processes ever write the same file. Note there is no iCloud equivalent of the
   `drive_sync` field in `get_status` - that best-effort sync readout reads Google
   Drive's own local database and is Drive-specific.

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

Run once after cloning:

```sh
uv run pre-commit install
```

This runs `ruff check`, `ruff format`, and `mypy` on every commit. To run it manually
against everything without committing:

```sh
uv run pre-commit run --all-files
```
