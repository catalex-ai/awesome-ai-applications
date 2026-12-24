# Task Planner

Keeps your to-do list in chat and turns a messy day into a plan you can finish. For anyone with more to do than time.

Throw tasks at it as they come. Ask what's next and it picks, given your time and deadlines. Tell it what you finished and it keeps the list straight.

## Things to say

- "add: dentist, invoice Sam by Thursday, gym"
- "I've got 40 minutes, what should I do?"
- "plan my tomorrow, meetings 10 to 12"
- "done with the invoice"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/task-planner/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- task-planner
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it.

## Where it works

Best on **WhatsApp**: you can add a task the moment you think of it. It also works on every other platform in
[the connection guide](../../CONNECT.md): WhatsApp, Slack, Google Chat, a web link and the CatalEx app.

Your Mac needs to be on for it to answer.

## What it can touch

- Keeps your list in its own folder on your Mac.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- It answers when you write. It doesn't send reminders on its own.
- It doesn't see your calendar; tell it your meetings.
- Each person gets their own notes, under a long random name it can't look up. It's also told never to share them.
  That is good protection, not a guarantee: connect it for people you trust.

## Make it yours

Installed, it lives in `~/catalex-agents/task-planner`. Edit `CLAUDE.md` there to change how it behaves. Get
newer versions with `connect.sh task-planner --update`, which keeps a backup of your file.
