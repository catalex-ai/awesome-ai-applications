# Repo Engineer

Takes a coding task in chat, does it on its own copy, tests it and hands you a branch. For developers who want small jobs done while they're away from the keyboard.

Describe a bug or a small feature. It makes its own copy, finds the cause, changes the code, runs your tests and leaves a branch called `agent/...` in your repository. You look at it, merge it and push it.

## Things to say

- "the CSV export drops the last row, fix it"
- "add a --dry-run flag to the import script"
- "how does login work in this codebase?"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/repo-engineer/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- repo-engineer --repo ~/code/my-project --test "python3 -m pytest -q"
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it.

## Where it works

Best on **Slack**: you hand it a bug from the thread where it was reported.
There it answers only you, the person who connected it. For several people, use WhatsApp or a web link. All platforms are in
[the connection guide](../../CONNECT.md): WhatsApp, Slack, Google Chat, a web link and the CatalEx app.

Your Mac needs to be on for it to answer.

## What it can touch

- Works in a private copy. Its git script never changes your checked-out files, your other branches or your remote.
- Runs one test command, which you choose. Tests run in Claude Code's sandbox with no internet, but that sandbox can write to your repository folder, so keep your work committed.
- Looks things up online.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- One job at a time.
- Tests that need the internet, a database or secrets won't pass in the sandbox.
- If the tests need installed packages, install them once in `~/catalex-agents/repo-engineer/repo`. They stay there between jobs.
- Limit who can message it: it changes code for whoever asks.

## Make it yours

Installed, it lives in `~/catalex-agents/repo-engineer`. Edit `CLAUDE.md` there to change how it behaves. Get
newer versions with `connect.sh repo-engineer --update`, which keeps a backup of your file.
