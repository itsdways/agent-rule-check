---
title: MCP Agent Resource Check
sdk: static
app_file: index.html
license: mit
---
# MCP Agent Resource Check

A tiny local diagnostic for MCP client capability differences. It serves one random synthetic resource and one harmless echo tool over stdio. Compare what reached the server in separate main, foreground, background, or direct-control runs. Nothing is installed by default; Python 3.10+ standard library only.

**Problem evidence:** [Claude Code #121607](https://github.com/anthropics/claude-code/issues/121607) reports background agents losing resource access while retaining MCP tools. This repository does not fix Claude Code and does not demonstrate that bug on an actual Claude installation. The included example is an intentionally simulated differential using real stdio requests. The official [MCP Inspector](https://github.com/modelcontextprotocol/inspector) and [conformance suite](https://github.com/modelcontextprotocol/conformance) are useful independent controls; this project focuses on comparing harness modes, not reinventing protocol conformance.

## Quick start

```sh
python3 -m unittest discover -s tests -v
python3 examples/generate.py
```

To collect real evidence, use **an isolated scratch agent project and only this synthetic fixture**. Configure the client's documented stdio MCP connection with executable `python3` and arguments `/absolute/path/probe.py serve --case foreground --log /absolute/path/foreground.jsonl`. Use fresh paths; existing logs are never overwritten. Case labels are manual, not detected by the fixture. Repeat for background mode and optionally main and direct-control runs, using a separate fixture launch and fresh evidence path. Restart the isolated client or its fixture server between cases; not during a run.

Ask each agent to call `probe_echo` as a positive control, then list and read the native MCP resource `probe://resource/marker`. Do not expose the marker through a tool or use shell/alternate adapters to retrieve the marker. Record whether the actual harness can invoke the resource. If it cannot, stop; don't work around authorization or restrictions. Use documented foreground/background options for the client version being tested. If a client retains a single MCP subprocess between agent modes, do not treat mixed requests as isolated evidence: use separate client sessions and one tested mode per process. Startup auto-discovery may itself request metadata.

```sh
python3 probe.py compare foreground.jsonl background.jsonl --out report.json
```

Open `index.html` locally to view the report. The static viewer is compatible with static web hosting, makes no network requests, and never uploads the selected local JSON.

## Interpretation

- **Read observed:** the fixture returned a successful resource response; this does not prove an agent saw it.
- **Read error observed:** a resource read reached the fixture but failed.
- **Tool OK, no resource read observed:** at least one successful tool request reached the fixture; no resource read was seen.
- **Target differential:** successful foreground read, successful background tool call, and no background read request. This is evidence of a request-level difference, not proof the background agent lacks capability. Model choice, configuration, dropped logs, or unconfirmed run attribution remain possible. A real client reproduction should include version, documented mode, exact prompt, and direct-control result. Repeat several trials.
- The random marker is emitted only through the resource. Logs record a hash of the marker and allowlisted method/outcome counts, never request parameters or marker content.

The server implements a minimal legacy stdio JSON-RPC fixture for MCP versions 2024-11-05 through 2025-11-25 (not the current modern transport; no claims of exhaustive conformance). It supports initialize, initialized notification, ping, tools/list, tools/call, resources/list, resources/read and an empty template list. No filesystem resources, OAuth, external APIs, tool side effects, or private data. Do not deploy it as a general-purpose server.

## Test scope

Seven tests cover real subprocess stdio interaction, successful and error resource responses, intentional missing-read differential, both-read control, duplicate/malformed input, and non-overwriting logs. No Claude account or live agent test is required or claimed. The example's deliberate omission is not a vendor bug reproduction.
