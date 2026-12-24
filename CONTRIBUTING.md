# Contributing

Each app is a standalone folder in `apps/<app-name>/`. Everything it needs lives there: code,
setup, docs, tests and evals. Nothing in one app imports from another. The only shared pieces are
`connect.sh` and `CONNECT.md`, which put an app on CatalEx, and [`kit/`](kit/README.md), which `connect.sh` copies
into agents that need storage, a schedule, Slack or Google.

A new app needs:

- a `README.md` that says what someone gets and how to start in one command or one prompt;
- a `SKILL.md` when Claude Code or Codex can set it up;
- synthetic examples, and tests and evals where they apply;
- its integrations, permissions and limits, written down;
- a row in the front page table: two or three lines on what it is, what it does for someone and how they use it.
  Everything else belongs in the app's own README.

To make it connectable, add an `agent/` folder:

- `CLAUDE.md`: how the agent behaves;
- `.claude/settings.json`: exactly what it may use. Anything not allowed is refused, because nobody is
  there to approve a request in a chat. Paths start with `./`. Deny edits to `./CLAUDE.md` and `./.claude/**`;
- `app.conf`: its name, tools, best platform, what to tell the person it needs, and a first message to test with.

Then run `./connect.sh <app-name>` and `python3 -m unittest discover -s tests`.

Use your own words and code, or credit the source and follow its license.

Never commit secrets or private data. Prefer read-only behavior by default, and clearly gate
anything that changes, sends or deletes something.
