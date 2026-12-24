# Interview Coach

Runs realistic mock interviews by chat and tells you exactly what to fix. For people preparing for a job interview.

Send the job advert and your CV. It asks what this interviewer would ask, one question at a time, pushes back like a real one, then tells you what landed and what to say instead.

## Things to say

- "here's the job advert and my CV"
- "mock interview, 5 questions, be tough"
- "how do I answer 'why are you leaving'?"
- "help me ask for more money"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/interview-coach/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- interview-coach
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it.

## Where it works

Best on **WhatsApp**: ten minutes on the bus is enough for one question. It also works on every other platform in
[the connection guide](../../CONNECT.md): WhatsApp, Slack, Google Chat, a web link and the CatalEx app.

Your Mac needs to be on for it to answer.

## What it can touch

- Reads your CV and searches for the company online.
- Keeps your practice notes in its own folder on your Mac.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- It helps you tell your own story. It won't invent experience.
- For practice before an interview, not for help during one.
- Each person gets their own notes, under a long random name it can't look up. It's also told never to share them.
  That is good protection, not a guarantee: connect it for people you trust.

## Make it yours

Installed, it lives in `~/catalex-agents/interview-coach`. Edit `CLAUDE.md` there to change how it behaves. Get
newer versions with `connect.sh interview-coach --update`, which keeps a backup of your file.
