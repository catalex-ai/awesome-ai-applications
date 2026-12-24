# Money Diary

Text it what you spent. It keeps the diary, adds it up exactly and tells you where it went. For people who give up on budgeting apps.

Text "coffee 4.50" and it's saved. Ask how the month looks and you get totals by category against your budgets. A small script does the sums, not the AI, so they're right.

## Things to say

- "lunch 12, bus 2.80"
- "how much on eating out this month?"
- "set groceries to 400 a month"
- "that coffee was 3.50, fix it"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/money-diary/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- money-diary
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it.

## Where it works

Best on **WhatsApp**: a text at the till is the only budgeting habit that sticks. It also works on every other platform in
[the connection guide](../../CONNECT.md): WhatsApp, Slack, Google Chat, a web link and the CatalEx app.

Your Mac needs to be on for it to answer.

## What it can touch

- Keeps your entries in its own folder on your Mac, as a CSV you can open.
- Runs only its own calculator.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- It never connects to a bank.
- One currency per diary.
- It reports and suggests; it isn't a financial adviser.
- Each person gets their own notes, and it's told never to share them. That's an instruction, not a lock: connect it for people you trust.

## Make it yours

Installed, it lives in `~/catalex-agents/money-diary`. Edit `CLAUDE.md` there to change how it behaves. Get
newer versions with `connect.sh money-diary --update`, which keeps a backup of your file.
