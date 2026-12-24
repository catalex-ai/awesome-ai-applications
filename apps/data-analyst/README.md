# Data Analyst

Send a spreadsheet, ask a question in plain words, get an exact answer and a chart. For teams with a CSV and a question.

Attach a CSV and ask. It checks the file for gaps and oddities, runs a real query (the AI doesn't do the sums) and answers with the number, a chart when that helps, and how it got there.

## Things to say

- "which region grew most since January?" (attach the CSV)
- "anything weird in this export?"
- "top 10 customers by revenue, without refunds"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/data-analyst/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- data-analyst
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it.

## Where it works

Best on **Slack**: you tag it in a thread, and the numbers land there for everyone to read.
There it answers only you, the person who connected it. For several people, use WhatsApp or a web link. All platforms are in
[the connection guide](../../CONNECT.md): WhatsApp, Slack, Google Chat, a web link and the CatalEx app.

Your Mac needs to be on for it to answer.

## What it can touch

- Reads CSV and TSV files you send, or that you put in its `files` folder.
- Runs only its own read-only queries. No internet.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- Excel files need exporting as CSV first.
- Everyone who can message it can ask about files in `files`. A file sent in one chat can't be opened from another.

## Make it yours

Installed, it lives in `~/catalex-agents/data-analyst`. Edit `CLAUDE.md` there to change how it behaves. Get
newer versions with `connect.sh data-analyst --update`, which keeps a backup of your file.
