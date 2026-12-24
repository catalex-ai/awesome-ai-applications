# Trip Planner

Plans a trip with you or your group chat: days that fit together, real opening hours, a running plan. For friends and families planning a trip.

Tell it where, when and what you like. It works out days that make sense on a map, checks opening hours and prices online, and remembers the plan, so you can change it from the airport.

## Things to say

- "5 days in Vietnam in March, two adults and a toddler, mid budget"
- "it's raining, swap today's plan"
- "what do we still have to book?"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/trip-planner/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- trip-planner
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it.

## Where it works

Best on **WhatsApp**: trips get planned in WhatsApp, and you can ask it things on the road. It also works on every other platform in
[the connection guide](../../CONNECT.md): WhatsApp, Slack, Google Chat, a web link and the CatalEx app.

Your Mac needs to be on for it to answer.

## What it can touch

- Searches the web.
- Keeps notes about your trip in its own folder on your Mac.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- It doesn't book or pay. It gives you the link.
- Prices and hours change; it tells you when and where it checked.
- Each person gets their own notes, under a long random name it can't look up. It's also told never to share them.
  That is good protection, not a guarantee: connect it for people you trust.

## Make it yours

Installed, it lives in `~/catalex-agents/trip-planner`. Edit `CLAUDE.md` there to change how it behaves. Get
newer versions with `connect.sh trip-planner --update`, which keeps a backup of your file.
