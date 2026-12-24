# Book Coach

Helps you write your book: remembers the story, unsticks scenes, gives honest notes in your voice. For people writing a novel, memoir or non-fiction book.

It keeps your book's bible (people, places, timeline, promises to the reader), helps when a scene won't move, and reads pages like a good editor: what works, what doesn't, what to try.

## Things to say

- "here's chapter 3, be honest"
- "I'm stuck: she has to leave but has no reason to"
- "what colour were Tom's eyes again?"
- "I wrote 600 words today"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/book-coach/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- book-coach
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it.

## Where it works

Best on **WhatsApp**: ideas come away from the desk, and it's a voice note or text away. It also works on every other platform in
[the connection guide](../../CONNECT.md): WhatsApp, Slack, Google Chat, a web link and the CatalEx app.

Your Mac needs to be on for it to answer.

## What it can touch

- Reads chapters you send.
- Keeps notes on your book in its own folder on your Mac.
- Searches the web for research.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- It coaches; it doesn't ghost-write the whole book.
- Keep your manuscript in your own files. Its notes aren't a backup.
- Each person gets their own notes, under a long random name it can't look up. It's also told never to share them.
  That is good protection, not a guarantee: connect it for people you trust.

## Make it yours

Installed, it lives in `~/catalex-agents/book-coach`. Edit `CLAUDE.md` there to change how it behaves. Get
newer versions with `connect.sh book-coach --update`, which keeps a backup of your file.
