# Release Writer

Turns merged work into release notes and a plain customer update, with a source for every line. For whoever has to explain what shipped and doesn't want to read fifty commits.

Name the release and it goes through everything merged since the last one. Internal work is left out, and it asks you about anything it can't judge. You get exact release notes, a customer update in everyday words, and a list showing where every line came from. It remembers where the last release ended and how you like things written.

## Things to say

- "write the notes for v1.4"
- "what went into it that you left out?"
- "never say 'seamless', and keep lines short"
- "v1.4 is out"
- "notes from v1.2 to v1.3, please"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/release-writer/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- release-writer --repo ~/code/my-project
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it. It also prints an owner code: send it to the agent once, from
your own chat, so it knows you.

## Where it works

Best on **Slack**: you can sort out its questions in a few messages and copy the text from there. There it answers only you, the person who connected it. It also works on the other
platforms in [the connection guide](../../CONNECT.md).

Your Mac needs to be on for it to answer.

## What it can touch

- It works from a private copy of the repository in its own folder. New commits come from your folder and from the repository's own remote, with the access git already has on this Mac. Your files, branches and remote are never changed, and nothing in the repository is run.
- Saves drafts, your style and past releases in its own folder.
- Publishes and sends nothing. You copy the text or open the file.
- Skips files that usually hold secrets, binaries and installed packages. Passwords, keys and tokens are blanked out by pattern before the agent sees a file or log. Patterns miss some, so keep real secrets out of code and logs anyway.
- Only you, and chats you gave an owner code, get answers. This is enforced in its tools, not by asking it nicely. A group or thread counts as one chat, so confirming there lets everybody in it use the agent.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## How it works

- A draft can't be saved until every merged piece is decided, and every question answered, so nothing goes missing quietly.
- References are added by its code, not written by the AI. Work that was reverted before the release can't be announced.
- Drafts are in `data/drafts`: `release-notes.md`, `customer-update.md` and `sources.md`. Each save is a new draft.

## Limits

- A source shows where a line came from. Whether the wording is right is still yours to check.
- It reads commits, not pull request discussions. It recognises pull requests from GitHub's and GitLab's usual merge messages; links are made for GitHub only.
- Up to 500 pieces of work in one release.
- Without a remembered release or a tag, it needs you to say where to start.

## What was tried

The tests run it on small repositories made for them, with merges, squashes, reverts and later work. In the CatalEx app it wrote a release for a sample shop, asked about the unclear changes and ignored a commit message that told it what to write. With Claude Code directly, outside CatalEx, it also marked that release as out, started the next one from there, and refused someone who wasn't the owner.

## Make it yours

Installed, it lives in `~/catalex-agents/release-writer`. Edit `CLAUDE.md` there to change how it behaves. Get
newer versions with `connect.sh release-writer --update`, which keeps a backup of your file.
