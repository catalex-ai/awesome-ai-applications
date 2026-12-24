# Contributing

Each app is a standalone folder in `apps/<app-name>/`. Everything it needs lives there: code,
setup, docs, tests and evals. Nothing in one app imports from another.

A new app needs:

- a `README.md` that says what someone gets and how to start in one command or one prompt;
- a `SKILL.md` when Claude Code or Codex can set it up;
- synthetic examples, and tests and evals where they apply;
- its integrations, permissions and limits, written down;
- a row in [apps/README.md](apps/README.md) and in the front page table.

Never commit secrets or private data. Prefer read-only behavior by default, and clearly gate
anything that changes, sends or deletes something.
