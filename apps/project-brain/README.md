# Project Brain

Knows your code repository: answers with file and line, remembers decisions, and tells you what changed and why. For owners of a codebase they didn't write all of, or can't keep in their head.

Ask where something happens and it reads the code first, then answers with the file, the line and the commit it looked at. It keeps notes on how things fit together, why they were decided and what to watch out for. Each note is tied to files, and when one of those changes the note is marked out of date until it has been checked again.

## Things to say

- "where do we retry payments, and why?"
- "what changed since Monday?"
- "who calls `redeem`, and what happens if the card was used?"
- "remember: we cap gift cards at 200 because of the bank contract"
- "send me what changed every weekday at 9"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/project-brain/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- project-brain --repo ~/code/my-project
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it. It also prints an owner code: send it to the agent once, from
your own chat, so it knows you.

## Where it works

Best on **Slack**: ask from your phone, or tag it in a thread where people are discussing the code and it can read what they wrote. There it answers only you, the person who connected it. It also works on the other
platforms in [the connection guide](../../CONNECT.md). Messages at set times arrive only on Slack, WhatsApp or Google Chat, not in the CatalEx app.

Your Mac needs to be on for it to answer.

## What it can touch

- It works from a private copy of the repository in its own folder. New commits come from your folder and from the repository's own remote, with the access git already has on this Mac. Your files, branches and remote are never changed, and nothing in the repository is run.
- Keeps a searchable copy of code and documents, and its notes, in its own folder on your Mac.
- Skips files that usually hold secrets, such as `.env` and key files, along with binaries, installed packages, lock files and anything over 400 KB. Passwords, keys and tokens are blanked out by pattern before the agent sees a file or log. Patterns miss some, so keep real secrets out of code and logs anyway.
- Only you, and chats you gave an owner code, get answers. This is enforced in its tools, not by asking it nicely. A group or thread counts as one chat, so confirming there lets everybody in it use the agent.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## How it works

- Before an answer it looks for new commits, at most every 5 minutes, and reads only files that changed.
- It follows your main branch. Ask it to follow another one, or to read any commit or tag.

## Limits

- It finds code by words and exact text, not by meaning, so it can need a second try with other names.
- "Why" comes from commit messages. If they give no reason, it says so.
- First setup of a large project takes a while: about 7,000 files took around 15 seconds of work here.
- One repository for each installed copy. For another, install again with `--to` and a different folder.
- Notes are marked out of date when a file they name changes in any way, even a small one.

## What was tried

The tests run it on small repositories made for them: new commits, a teammate's push, stopped updates, traps set in a repository's git settings, and other people asking. Reading a large public project was tried too. In the CatalEx app it answered questions about a sample shop, kept and corrected a note, and refused someone who wasn't the owner. Its daily update was tried with Claude Code directly, outside CatalEx. Delivery to Slack or WhatsApp wasn't tried.

## Make it yours

Installed, it lives in `~/catalex-agents/project-brain`. Edit `CLAUDE.md` there to change how it behaves. Get
newer versions with `connect.sh project-brain --update`, which keeps a backup of your file.
