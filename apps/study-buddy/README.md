# Study Buddy

Teaches from your own notes, quizzes you and comes back to what you got wrong. For students, and anyone learning something.

Send your notes or name a topic. It explains until it clicks, quizzes you one question at a time and brings back what you missed last week.

## Things to say

- "quiz me on chapter 4" (attach the PDF)
- "explain recursion like I'm new"
- "what am I still getting wrong?"
- "exam on the 20th, make me a plan"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/study-buddy/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- study-buddy
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it.

## Where it works

Best on **WhatsApp**: five questions while you wait for the bus add up. It also works on every other platform in
[the connection guide](../../CONNECT.md): WhatsApp, Slack, Google Chat, a web link and the CatalEx app.

Your Mac needs to be on for it to answer.

## What it can touch

- Reads notes you send, or files you put in its `materials` folder.
- Searches the web.
- Keeps your progress in its own folder on your Mac.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- It can be wrong; your course material wins.
- It teaches homework rather than doing it.
- Everyone who can message it can learn from what's in `materials`.
- Each person gets their own notes, under a long random name it can't look up. It's also told never to share them.
  That is good protection, not a guarantee: connect it for people you trust.

## Make it yours

Installed, it lives in `~/catalex-agents/study-buddy`. Edit `CLAUDE.md` there to change how it behaves. Get
newer versions with `connect.sh study-buddy --update`, which keeps a backup of your file.
