# Talk Funny

The funny one in the chat. Quote a message and say "reply to this" or "roast Rohan", and it sends one
punchy line back, built from their own words, in the voice of a character with an enormous ego.

It always replies itself. It never offers you drafts to pick from.

## Things to say

- "reply to this" (quoting a message)
- "roast Rohan"
- "roast me"
- "make this funnier: running late, sorry"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/talk-funny/SETUP.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- talk-funny
```

To add the character to an agent you already have, give it [SKILL.md](SKILL.md) as its instructions.

## Where it works

Best on **WhatsApp**, in a group you choose: quote a message and tag yourself, and it answers from your number. It
also works on Slack, Google Chat, a web link and the CatalEx app. See [the connection guide](../../CONNECT.md).

Your Mac needs to be on for it to answer.

## What it can touch

Only the chat it's in. It has no files, web or commands. It runs on your Mac through your Claude account, and
CatalEx Cloud carries the messages.

## Limits

- It mocks people. It aims at what they said, never at who they are or at a real loss, but choose chats where
  that's welcome.
- It uses Opus. In blind tests it landed a real laugh several times as often there as on Sonnet.

## How it was made

One skill file, built on humour research (a joke needs a violation that is also clearly benign), Joe Toplyn's
late-night joke method, the Digital Twin's humour rules and the owner's own funny or not-funny ratings, then
improved against a blind Opus judge.
