# Code Reviewer

Reviews a branch, a diff or a public pull request and reports only real problems. For teams who want a second pair of eyes before merging.

Ask it to review a branch and it reads the change and the code around it, then lists what would actually break, worst first, with the file, the line and a fix. If the change is fine, it says so.

## Things to say

- "review feature/checkout against main"
- "is this safe to merge?" (paste a diff or a public pull request link)
- "why was the retry added in payments.py?"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/code-reviewer/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- code-reviewer --repo ~/code/my-project
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it.

## Where it works

Best on **Slack**: you tag it in the thread where a pull request is posted, and its answer lands there for everyone to read.
There it answers only you, the person who connected it. For several people, use WhatsApp or a web link. All platforms are in
[the connection guide](../../CONNECT.md): WhatsApp, Slack, Google Chat, a web link and the CatalEx app.

Your Mac needs to be on for it to answer.

## What it can touch

- Reads one repository through a small read-only git script. It has no command that writes.
- Opens public web pages, such as a public pull request.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- It sees branches your computer has. Run `git fetch` first for a teammate's branch.
- For a private pull request, name its branch instead of pasting the link.
- It doesn't run your tests or post on GitHub.

## Make it yours

Installed, it lives in `~/catalex-agents/code-reviewer`. Edit `CLAUDE.md` there to change how it behaves. Get
newer versions with `connect.sh code-reviewer --update`, which keeps a backup of your file.
