# Agent Rule Check

A small, read-only Git worktree scope check for agent sessions and human edits. Tell it which files may change, then check the worktree before committing. No dependencies or project configuration commands.

**Requirements:** Node.js 18+ and Git. Start with a clean worktree, make your edits, then run:

```sh
node /path/to/agent-rule-check/check.mjs --repo /path/to/project --allow src/ --allow README.md --json
```

- A literal path such as `README.md` matches exactly one path. A trailing slash includes descendants of that directory, so `src/` never matches `src-other/`. Rules are relative to the Git repository root, use forward slashes, and do not expand globs.
- Repeat `--allow` for more paths and optionally add `--require README.md` to require at least one observed change matching that rule. A required path must be allowed too. This only checks whether the path changed, not whether its contents or tests are correct.
- Checks staged, unstaged and non-ignored untracked paths in Git status. Both endpoints of a detected rename or copy must be in scope. Use `--json` for machine-readable output.
- Exit codes: **0** pass, **1** scope violation or required change absent, **2** invalid usage/Git failure/invalid UTF-8 path.

## Why check this?

A [Dec 23 report](https://github.com/openai/codex/issues/70202) described an agent editing outside the requested scope while reporting otherwise. A [Dec 28 report](https://github.com/openai/codex/issues/71285) describes inconsistent restatement of project instructions. This checker tests one observable outcome; it does not infer what instructions a model received or why it acted.

## Limits

This is an **after-the-fact check**, not a sandbox. It does not attribute edits, inspect diffs or print file contents, check ignored files, report previously committed changes, or inspect individual paths inside submodules. Git can examine file metadata and contents internally to determine status; the checker itself reads only Git's status output. It will not detect unauthorized reads, network activity, or modifications made and undone. Run it **before committing** and use an independently enforced sandbox where that matters.

Run the synthetic repository tests with `node --test`. MIT licensed.

## MCP resource capability check

The [MCP resource diagnostic](mcp-resource-check/README.md) uses a synthetic stdio fixture and report comparison to test foreground/background tool and resource requests. It is a separate, standard-library Python tool, motivated by [Claude Code #121607](https://github.com/anthropics/claude-code/issues/121607). No live Claude reproduction is claimed.

Try the verified, free browser version in the [Developer Diagnostics Lab](https://huggingface.co/spaces/itsdways/developer-diagnostics-lab).
