# Research Desk

Answers a question from several real sources, with links, and says what's still uncertain. For teams and curious people who need an answer they can check.

Ask a question worth ten browser tabs. It reads several sources, compares them and gives you the answer in a few lines with links, including where the sources disagree.

## Things to say

- "compare the three main heat pump subsidies in Germany right now"
- "is this claim true?" (paste it)
- "what changed in the new EU battery rules, and does it affect e-bikes?"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/research-desk/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- research-desk
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it.

## Where it works

Best on **Slack**: you tag it in a discussion, and the answer and its links land there.
There it answers only you, the person who connected it. For several people, use WhatsApp or a web link. All platforms are in
[the connection guide](../../CONNECT.md): WhatsApp, Slack, Google Chat, a web link and the CatalEx app.

Your Mac needs to be on for it to answer.

## What it can touch

- Searches and reads public web pages.
- Reads files you send.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- It can't get past logins or paywalls.
- Not legal, medical or financial advice.

## Make it yours

Installed, it lives in `~/catalex-agents/research-desk`. Edit `CLAUDE.md` there to change how it behaves. Get
newer versions with `connect.sh research-desk --update`, which keeps a backup of your file.
