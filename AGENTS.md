# AGENTS.md

Instructions for coding agents. `CLAUDE.md` is a symlink to this file.

Read [CONTRIBUTING.md](CONTRIBUTING.md) before you change anything: its rules for setup, tests and commits apply to agents too. Run `mise run hooks` before the first commit, and never bypass the git hooks with `--no-verify`.

## Architecture

This is a dual-mode project: the same logic is exposed as both a **Click CLI** and a **MCP server** (`MCPServer` from the MCP Python SDK 2.x) for AI assistant use.

### Core Data Flow

1. `cli.py` or `server.py` receives a command/tool call
2. Inputs are validated via Pydantic models in `models.py`
3. `switch_client()` context manager in `client.py` creates the `NintendoParental` client and an `aiohttp` session
4. Business logic in the tool modules (`devices.py`, `summary.py`, `playtime.py`, `device_settings.py`, `players.py`, `applications.py`, `auth.py`) calls the underlying library
5. Results are returned as formatted markdown strings (or JSON if `response_format="json"`)

### Key Modules

| Module | Role |
| --- | --- |
| `server.py` | MCP server setup, lifespan, and tool imports (tools must be imported *after* `mcp` is initialized) |
| `cli.py` | Click CLI; each subcommand delegates to the same functions used by MCP tools, mostly through `_run_tool()` |
| `devices.py` | Tools to list devices, get device details and today's summary |
| `summary.py` | Monthly summary tool and the shared loading of monthly summaries (with cache) |
| `playtime.py` | Per-day playtime breakdown tool |
| `device_settings.py` | Tools that change device settings (limits, timer, bedtime, restrictions) and clear the cache |
| `players.py`, `applications.py` | Player and application tools |
| `tools.py` | Helpers shared by the tool modules: `model_tool()`, `get_device()`, `tool_annotations()`, `list_device_items()` |
| `client.py` | `switch_client()` async context manager for creating and tearing down the aiohttp session and Nintendo client |
| `models.py` | Pydantic input models with strict validation (`extra="forbid"`) |
| `device_cache.py` | Resolves device names→IDs; caches locally to avoid repeated API calls |
| `data_cache.py` | Caches monthly summary responses; always re-fetches current month |
| `credentials.py` | XDG-compliant token storage under `~/.config/switch-parental-controls/` |
| `nintendo_compat.py` | Workaround for `pynintendoparental` (app version sent to the API), applied on import of the package; remove once upstream sends a newer version |
| `utils.py` | `ToolError` and `handle_error()` for consistent error messages; `to_json()` for pretty-print JSON |

### Shared State

Both CLI and MCP tools share a `_state` dict (in `server.py`) holding:

- `client`: Initialized `NintendoParental` instance
- `http_session`: Active `aiohttp.ClientSession`
- `timezone`, `lang`: Locale settings from env vars
- `pending_auth`: Authenticator object during OAuth flow

### Tool Registration Pattern

MCP tools are registered via `@model_tool(name, InputModel, tool_annotations(...))` (in `tools.py`) in their respective modules; only a tool without arguments uses `@mcp.tool()`. `model_tool` exposes every field of the input model as a top-level argument with its description, builds the model from the arguments (so its validators run) and passes it to the function as `params`. The modules are imported in `server.py` after `mcp` is initialized — importing before initialization would break decorator registration.

The docstring is the tool description clients see: say in the first line what the tool does, then when to use it instead of its sibling tools, what it returns and the exact empty and error messages. Arguments are described in the `Field(description=...)` of the input model, not in the docstring.

Tool bodies follow one pattern: `device = get_device(params.device_id)` inside `try`, and `except Exception as e: return handle_error(e)`. Helpers raise `ToolError` with a finished error message, which `handle_error()` returns unchanged.

## Device Resolution

Devices can be specified by ID or name (case-insensitive). If only one device exists, it auto-selects. Resolution goes through `resolve_device_id()` which reads from the local device cache.

## Testing Patterns

- All async tests use `asyncio_mode = "auto"` (configured in `pyproject.toml`)
- Shared mock factories (`make_mock_device`, `make_mock_client`) live in `conftest.py`
- Mock the `NintendoParental` client at module level; patch `switch_client` to return `(mock_client, mock_session)`

## Documentation

- When a change touches what the docs describe, update every document that describes it in the same change: README.md, SECURITY.md, skills/switch-parental-controls/SKILL.md and DOCKERHUB.md (see CONTRIBUTING.md).
- DOCKERHUB.md is the page on Docker Hub, set by the publish workflow on every release. Keep its quick start, environment variables, commands, MCP tools and tags in step with the README. Docker Hub takes at most 25,000 bytes, and every link must be an absolute URL.

## Skill

Always edit `skills/switch-parental-controls/SKILL.md` inside this project. Never edit a globally installed copy of the skill (for example in `~/.claude/skills/`): it will be overwritten.

## Environment Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `SWITCH_PARENTAL_CONTROLS_SESSION_TOKEN` | — | Nintendo session token |
| `SWITCH_PARENTAL_CONTROLS_TIMEZONE` | `Europe/London` | IANA timezone |
| `SWITCH_PARENTAL_CONTROLS_LANG` | `en-GB` | Language code |
| `XDG_CONFIG_HOME` | `~/.config` | Base dir for credentials and cache |
