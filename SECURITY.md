# Security

## Reporting a vulnerability

Please report vulnerabilities privately through [GitHub security advisories](https://github.com/udondan/switch-parental-controls/security/advisories/new), not in a public issue.

## Scope

`switch-parental-controls` is a CLI and an MCP server for the Nintendo Switch Parental Controls API, accessed through the [`pynintendoparental`](https://github.com/pantherale0/pynintendoparental) library. It sends requests only to Nintendo, with the session token of your Nintendo Account.

### Session token

The session token gives access to the parental controls of every console linked to the account. It is read from `SWITCH_PARENTAL_CONTROLS_SESSION_TOKEN` or, if that is not set, from `~/.config/switch-parental-controls/credentials` (under `XDG_CONFIG_HOME` if set). `login` and the MCP tool `switch_complete_login` write that file with mode `0600` and its directory with mode `0700` on POSIX systems, and tighten an existing file or directory with wider permissions. On systems without POSIX file modes, they are written with the default permissions. `logout` deletes the file.

`switch-parental-controls login` prints an `export SWITCH_PARENTAL_CONTROLS_SESSION_TOKEN=...` line after saving the token, so it shows up in your terminal. The MCP tool `switch_complete_login` saves the token but never returns it, so it stays out of the conversation with the AI assistant.

### Personal data

The tools read data about the children who use the consoles: device and player names, playtime per day and per application, limits, bedtime and content restrictions. Through the MCP server, this data goes to the AI assistant and its model provider.

Local caches live next to the credentials file. On POSIX systems, they are written with mode `0600` and their directories with mode `0700`, and existing ones with wider permissions are tightened on the next write:

- `devices`: the names and IDs of the consoles.
- `cache/<device-id>/<YYYY>-<MM>.json`: the raw monthly summaries of past months.

`clear-cache` (CLI) and `switch_clear_cache` (MCP) delete the monthly summaries.

### Changes to devices

The setter commands and MCP tools change the real settings of the console right away: daily playtime limit, extra playtime, timer mode, per-day restrictions, restriction mode, content restriction level, bedtime, and the allow list of applications. An AI assistant connected to the MCP server can call them like any other tool. Their MCP annotations mark them as not read-only, so clients that ask before such calls can do so.

Text in the results, like device, player and application names, comes from the Nintendo Account and is passed on as it is.

### Transport and rights

The MCP server only runs over stdio. It opens no network port.

Nothing needs elevated rights. The Docker image runs as the unprivileged user `switch` (uid 10001) and keeps the credentials file and the caches in `/data`.

## Verifying releases

The Docker image `udondan/switch-parental-controls` is signed with [cosign](https://github.com/sigstore/cosign) keyless signing by the publish workflow, through GitHub OIDC and the public Sigstore log. The workflow runs for a release tag, or from `main` when a release is finished by hand. To verify a tag:

```sh
cosign verify udondan/switch-parental-controls:<version> \
  --certificate-identity-regexp '^https://github\.com/udondan/switch-parental-controls/\.github/workflows/publish\.yml@refs/(tags/v|heads/main$)' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

The image also carries build provenance and an SBOM. The package on PyPI is uploaded through Trusted Publishing from the same workflow.
