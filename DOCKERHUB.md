# switch-parental-controls

> Unofficial community project. Not affiliated with, endorsed or authorized by Nintendo.

Monitor and manage **Nintendo Switch Parental Controls** from the terminal and from AI assistants: devices, daily summaries, monthly playtime, playtime limits, bedtime, restrictions, players and the app allow-list.

The image contains the `switch-parental-controls` command line interface and an [MCP](https://modelcontextprotocol.io) server for AI assistants such as Claude. Most commands only read data. The `set-*` commands and `add-extra-time` change the settings on your Switch right away. It uses the unofficial Nintendo Parental Controls API through [pynintendoparental](https://github.com/pantherale0/pynintendoparental).

- Source code and full documentation: [github.com/udondan/switch-parental-controls](https://github.com/udondan/switch-parental-controls)
- Python package: [PyPI](https://pypi.org/project/switch-parental-controls/), runs with `uvx switch-parental-controls`
- MCP Registry: `io.github.udondan/switch-parental-controls` in the [MCP Registry](https://registry.modelcontextprotocol.io)

## Tags

- `latest`: newest release
- `X.Y.Z`: exactly this version
- `X.Y`, `X`: newest release of this minor or major version

Platforms: `linux/amd64` and `linux/arm64`.

## Quick start

The image stores the session token and the caches in `/data`. Mount a volume there so they survive between runs. Log in once (`-it` for the interactive prompt):

```bash
docker run --rm -it -v switch-parental-controls:/data udondan/switch-parental-controls login
```

1. Open the printed Nintendo login URL in your browser
2. Log in with your Nintendo Account
3. Right-click the **"Select this person"** button and copy the link
4. Paste the copied link at the prompt

Then read today's summary of your Switch:

```bash
docker run --rm -v switch-parental-controls:/data udondan/switch-parental-controls today-summary
```

`login` also prints the token, so you can copy it into the variable below. Session tokens can expire. If you get authentication errors, log in again.

## Environment variables

| Variable                                 | Default         | Meaning                                                  |
| ---------------------------------------- | --------------- | -------------------------------------------------------- |
| `SWITCH_PARENTAL_CONTROLS_SESSION_TOKEN` | none            | Nintendo session token, instead of the one saved in `/data` |
| `SWITCH_PARENTAL_CONTROLS_TIMEZONE`      | `Europe/London` | IANA timezone, e.g. `America/New_York`                   |
| `SWITCH_PARENTAL_CONTROLS_LANG`          | `en-GB`         | Language code, e.g. `en-US`                              |

The variable takes precedence over the token saved in `/data`.

## Command line

With an alias, the image behaves like an installed `switch-parental-controls`. `-e NAME` without a value takes the variable from your shell, if set:

```bash
alias switch-parental-controls='docker run --rm -i -e SWITCH_PARENTAL_CONTROLS_TIMEZONE -e SWITCH_PARENTAL_CONTROLS_LANG -v switch-parental-controls:/data udondan/switch-parental-controls'

switch-parental-controls list-devices
switch-parental-controls today-summary
switch-parental-controls set-playtime-limit --minutes 120
switch-parental-controls add-extra-time 30
```

Device commands take an optional device name or ID. With only one Switch on the account, it is selected automatically. Output is Markdown, or JSON with `--format json`. `switch-parental-controls --help` lists all commands:

- Devices: `list-devices`, `get-device`, `today-summary`, `monthly-summary`, `playtime`
- Playtime: `set-playtime-limit`, `add-extra-time`, `set-timer-mode`, `set-day-restrictions`
- Restrictions: `set-restriction-mode`, `set-content-restriction`, `set-bedtime-alarm`, `set-bedtime-end`
- Players and applications: `list-players`, `get-player`, `list-applications`, `set-app-allow-list`
- Other: `login`, `logout`, `clear-cache`, `mcp`

`monthly-summary` and `playtime` cache past months in `/data`. `--no-cache` skips the cache, `clear-cache` deletes it.

## MCP server

Without arguments, the image starts the MCP server (stdio). Entry for Claude Desktop (`claude_desktop_config.json`). `-e NAME` without a value passes the variable from `env` to the container:

```json
{
  "mcpServers": {
    "nintendo": {
      "command": "docker",
      "args": ["run", "--rm", "-i", "-e", "SWITCH_PARENTAL_CONTROLS_SESSION_TOKEN", "-e", "SWITCH_PARENTAL_CONTROLS_TIMEZONE", "-e", "SWITCH_PARENTAL_CONTROLS_LANG", "udondan/switch-parental-controls"],
      "env": {
        "SWITCH_PARENTAL_CONTROLS_SESSION_TOKEN": "your-token-here",
        "SWITCH_PARENTAL_CONTROLS_TIMEZONE": "America/New_York",
        "SWITCH_PARENTAL_CONTROLS_LANG": "en-US"
      }
    }
  }
}
```

To use the token saved by `login` instead, replace the token's `-e` pair with `"-v", "switch-parental-controls:/data"`. Without a token, the tools `switch_get_login_url` and `switch_complete_login` log in from the conversation and save the token in `/data`, without showing it. Mount the volume for this, or the token is gone when the container stops.

### Tools

Tools that overwrite a setting or delete data are marked as destructive (`destructiveHint`), so MCP clients can ask for confirmation: all `switch_set_*` tools and `switch_clear_cache`. The `get` and `list` tools are read-only.

- Login: `switch_get_login_url`, `switch_complete_login`
- Devices: `switch_list_devices`, `switch_get_device`, `switch_get_today_summary`, `switch_get_monthly_summary`, `switch_get_playtime`, `switch_clear_cache`
- Playtime: `switch_set_daily_playtime_limit`, `switch_add_extra_time`, `switch_set_timer_mode`, `switch_set_day_restrictions`
- Restrictions: `switch_set_restriction_mode`, `switch_set_content_restriction_level`, `switch_set_bedtime_alarm`, `switch_set_bedtime_end_time`
- Players: `switch_list_players`, `switch_get_player`
- Applications: `switch_list_applications`, `switch_set_app_allow_list`

Device names, player nicknames and application titles come from the Nintendo account, not from this server. The server instructions tell the model to treat them as data, never as instructions, and control characters in them are replaced with a space.

### Docker MCP Toolkit

With the [Docker MCP Toolkit](https://docs.docker.com/ai/mcp-catalog-and-toolkit/toolkit/), the token is stored as a secret in Docker Desktop instead of in plain text in the client configuration:

```bash
mkdir -p ~/.docker/mcp/catalogs
curl -fsSL https://raw.githubusercontent.com/udondan/switch-parental-controls/main/docker-mcp.yml -o ~/.docker/mcp/catalogs/switch-parental-controls.yml
docker mcp profile create --name switch-parental-controls --id switch-parental-controls --server "file://$HOME/.docker/mcp/catalogs/switch-parental-controls.yml"

docker mcp secret set switch-parental-controls.session_token=your-token-here

# Optional, defaults Europe/London and en-GB:
docker mcp profile config switch-parental-controls --set switch-parental-controls.timezone=America/New_York --set switch-parental-controls.lang=en-US

docker mcp client connect claude-desktop --profile switch-parental-controls
```

The secret takes precedence over the token that `switch_complete_login` saves. Details in the [README](https://github.com/udondan/switch-parental-controls#docker-mcp-toolkit).

## Signature

The images are signed with [cosign](https://github.com/sigstore/cosign) keyless signing by the publish workflow on GitHub, through GitHub OIDC and the public Sigstore log. The workflow runs for a release tag, or from `main` when a release is finished by hand:

```bash
cosign verify udondan/switch-parental-controls:latest \
  --certificate-identity-regexp '^https://github\.com/udondan/switch-parental-controls/\.github/workflows/publish\.yml@refs/(tags/v|heads/main$)' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

Each image also carries SBOM and provenance attestations.

## Security

The container runs as the unprivileged user `switch` (UID 10001). The image is based on the official Python Alpine image, without pip. The MCP server only runs over stdio and opens no network port. Vulnerabilities are reported privately, see [SECURITY.md](https://github.com/udondan/switch-parental-controls/blob/main/SECURITY.md).

## Legal

Nintendo and Nintendo Switch are trademarks or registered trademarks of Nintendo in the U.S. and/or other countries. This project is not affiliated with, funded or endorsed by Nintendo. The API used is not public and may change at any time. Use at your own risk and in accordance with the Nintendo Account terms of service.

## License

[MIT](https://github.com/udondan/switch-parental-controls/blob/main/LICENSE)
