# Contributing

## Setup

You need [mise](https://mise.jdx.dev/). It installs uv, Node.js and the workflow linters in the versions of `mise.toml`, and uv installs the Python version from `.python-version`. Dependencies are locked in `uv.lock`.

```sh
mise install          # tools from mise.toml
mise run install      # .venv with all dependencies from uv.lock (uv sync)
mise run hooks        # install the git hooks, once per clone
```

For the git hooks you also need [qlty](https://docs.qlty.sh/cli/quickstart) and [jq](https://jqlang.org/download/). A hook that misses a tool stops with a message and a link.

`mise run hooks` installs the hook in `.githooks` as a symlink in the hooks directory of the repository, which all worktrees share. Run it again in the main checkout after a hook was added. Don't set `core.hooksPath` and don't skip a hook with `--no-verify`.

- pre-commit: `ruff check` and `ruff format --check` like `mise run lint`, `qlty check --all`, and the qlty smells that are new against `origin/main`, as the qlty job of CI. When the commit changes `.github/` or `mise.toml`, also `actionlint` (with shellcheck) and `zizmor --offline` in the versions of `mise.toml`. It needs the `.venv` of `mise run install`. The slow checks stay out: `mise run lint-tools`, the tests, the integration tests and the Docker build run in CI.

After changing dependencies in `pyproject.toml`, update `uv.lock` with `uv lock` and commit both. CI installs with `uv sync --locked` and fails if they don't match.

Other tasks:

```sh
mise run lint             # ruff check and ruff format --check
mise run lint-fix         # ruff check --fix
mise run format           # ruff format
mise run lint-tools       # check the MCP tool definitions with tdqs, report in tdqs.md
mise run run              # start the MCP server over stdio
mise run inspect          # open the MCP Inspector in the browser (needs npx)
mise run build            # build the wheel and sdist into dist/
mise run docker-build     # build the wheel, then the image udondan/switch-parental-controls
mise run docker-register  # add the image to a Docker MCP Toolkit profile (optional profile argument)
mise run docker           # both of the above
```

The locally built `udondan/switch-parental-controls:latest` takes the place of the published image, so the Docker MCP Toolkit runs the local build. `docker pull udondan/switch-parental-controls` switches back.

## Code quality

CI fails on any of these, so run them before pushing:

```sh
mise run lint
mise run lint-tools
qlty check --all
qlty smells --all
```

[qlty](https://qlty.sh) uses `.qlty/qlty.toml`. `qlty check --all` must report no issues, and a pull request must not add code smells (complexity, duplication, many parameters or returns) compared to main.

`mise run lint-tools` scores the MCP tool definitions with `tdqs lint`. Every warning or error fails, except the known false positive that `switch_set_day_restrictions` may be shadowed by `switch_clear_cache`.

When you change a workflow in `.github/`, check it with `actionlint` and `zizmor .`, which mise installs.

## Tests

```sh
mise run test               # unit tests
mise run test-coverage      # unit tests with coverage, writes coverage.xml
mise run test-integration   # integration tests against the real Nintendo API
```

A single test:

```sh
uv run pytest tests/test_devices.py::test_specific_name -v
uv run pytest tests/test_cli.py -k "test_list_devices" -v
```

Every change needs unit tests and integration tests. Unit tests never call Nintendo: they mock the `NintendoParental` client and patch `switch_client`, with the mock factories in `tests/conftest.py`. Integration tests live in `tests/test_integration.py`, are marked `@pytest.mark.integration` and are read-only: they must never change a setting on the account. Changes to the setters are covered by unit tests only.

Every line must be covered by the unit tests alone. `mise run test-coverage` fails below 100%, and Codecov checks the project and every changed line of a pull request against 100%.

## The real Nintendo account

The integration tests run against a real Nintendo Account. They need `SWITCH_PARENTAL_CONTROLS_SESSION_TOKEN`, from the environment or from a `.env` file in the repository root (ignored by git). Without it they are skipped. Use a token of your own account, run them one at a time and never in loops: bursts of requests look suspicious to Nintendo.

To check a setter by hand, use `switch-parental-controls` through `uv run` or the MCP Inspector on your own console, and set the value back afterwards. The setters change the console right away.

In CI, the integration tests run in the Test workflow with the token of one shared account, stored as a repository secret. All runs share that account, so every job waits for its turn through [boarding-gate](https://github.com/udondan/boarding-gate), one run at a time. Pull requests from forks don't get the secret and skip the integration tests.

On pull requests, the `changes` job of `.github/workflows/test.yml` (`dorny/paths-filter`) decides whether the tests and the Docker job run. When the code or the image start depending on another file, add it to that filter, or the tests silently skip.

CodeQL (`.github/workflows/codeql.yml`) runs from the Test workflow, one analysis per language, each only when its `codeql-<language>` filter matches. The `required` job covers it: a skipped analysis passes, and an analysis fails on an open alert of severity `error` or of security severity high or above. Fix such an alert, or dismiss a false positive on GitHub with its reason (for example "used in tests"): a dismissed alert no longer blocks.

## Documentation

When you add or change a feature, update in the same pull request:

- `README.md`, the reference for users. Every heading that belongs in the table of contents needs an explicit anchor with the kebab-case slug of its text, like `## <a name="my-section"></a>My Section`. PyPI strips the `id` of headings, so without the anchor the links of the table of contents do nothing there.
- `skills/switch-parental-controls/SKILL.md`, if the feature is part of the CLI: a description, usage and concrete examples of the new command or option.
- `SECURITY.md`, if the change touches what it describes: the token, stored data, changes to devices, transport or the release signatures.
- `DOCKERHUB.md`, the page of the image on Docker Hub, if the change touches its quick start, environment variables, commands, MCP tools or tags. The publish workflow sets it on every release. Docker Hub takes at most 25,000 bytes, and every link must be an absolute URL.

## Commits

Commit messages and pull request titles follow [Conventional Commits](https://www.conventionalcommits.org/):

- `feat:` and `fix:` only for changes to the shipped package: a new feature, or a fix of broken behavior.
- `build(deps):` for updates of runtime dependencies.
- `chore:` for everything else that doesn't ship: tooling, CI, tests, development dependencies (`chore(deps):`).
- `docs:` for documentation, `refactor:`, `perf:`, `test:` and `revert:` as usual.

A scope is optional and not restricted. Pull requests are squash merged, and the commit takes the title of the pull request. `.github/workflows/pr-conventional-title.yml` checks that the title is a conventional commit.

## Releases

[release-please](https://github.com/googleapis/release-please) reads the commits on main and keeps a release pull request open. `feat`, `fix`, `perf`, `revert`, `docs` and `build(deps)` commits appear in the changelog. Don't edit the version by hand: release-please sets it in `pyproject.toml`, `uv.lock` and `server.json`. Each release publishes the package to PyPI, the signed image to Docker Hub with the description from `DOCKERHUB.md` and the server to the MCP Registry.

When a publish run of a release fails, fix the cause on main and start the Publish workflow by hand with the tag of the release (`gh workflow run publish.yml --ref main -f tag=v1.2.3`). A re-run of the failed run would use the workflow of the tag. The run skips what is published already, so it only adds what is missing. It builds from the tag, so only fixes of the workflow reach the release this way; a fix of the code or of `server.json` needs a new release.
