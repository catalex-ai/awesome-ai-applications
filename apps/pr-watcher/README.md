# PR Watcher

Watches pull requests on GitHub, reviews each new version once, and tells you the real problems and who is waited on. For people whose pull requests wait too long, or get merged without a proper look.

It checks at the times you choose. A new pull request, or a new version of an old one, is read together with the code around it, and you get a message only when there is something to tell: the verdict, each problem with file and line, and a fix. Once a day it adds who is waited on, worked out from GitHub's own record.

## Things to say

- "watch acme/shop, and check at 9, 1 and 5"
- "review pull request 42"
- "what's waiting on me?"
- "write a comment for 42 about the double charge"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/pr-watcher/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- pr-watcher
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it. It also prints an owner code: send it to the agent once, from
your own chat, so it knows you.

For private repositories, or more than a few pull requests, add a GitHub key. It shows you the steps:

```bash
cd ~/catalex-agents/pr-watcher && python3 github.py setup
```

## Where it works

Best on **Slack**: the review arrives where you already talk about code. There it answers only you, the person who connected it. It also works on the other
platforms in [the connection guide](../../CONNECT.md). Messages at set times arrive only on Slack, WhatsApp or Google Chat, not in the CatalEx app.

Your Mac needs to be on for it to answer.

## What it can touch

- Reads pull requests and files on GitHub in the repositories you name, through GitHub's API.
- Public repositories work without a key. For private ones you make a fine-grained token limited to the repositories you pick. It is kept in your Mac's Keychain. The sign-in of `git` or `gh` on your Mac is never used.
- Posts a comment only from a numbered draft you said yes to. The text is posted exactly as you saw it, once, and not if the pull request changed in the meantime. A scheduled run can't post at all.
- Can't merge, approve, close or change code.
- Only you, and chats you gave an owner code, get answers. This is enforced in its tools, not by asking it nicely. A group or thread counts as one chat, so confirming there lets everybody in it use the agent.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## How it works

- Pull requests already open when you start are listed, not reviewed, until they change or you ask.
- Every finding is checked to point at a line that exists in that version.

## Limits

- It reads code; it doesn't run it or the tests.
- Without a key GitHub allows 60 requests an hour, shared by everything on your network, which is enough for a small repository. With one it is 5,000.
- It checks at set times, up to 12 a day, up to 3 reviews each time. It isn't instant.
- Drafts are reviewed once they are ready. In a very large pull request it sees the first 300 files.
- Comments go on the pull request as a whole, not on single lines.
- GitHub.com only, not GitHub Enterprise Server or GitLab.
- Whether you approved a comment is something it has to understand from your words. The code makes sure of the rest: your chat, that draft, that text, once.

## What was tried

The tests run it against a pretend GitHub, including limits, repeats and failed posts. In the CatalEx app it started watching a real public repository without a key. With Claude Code directly, and a pretend GitHub, it found the planted payment bugs, ignored text telling it to approve, posted one approved comment, refused someone who wasn't the owner and ran its checks at set times. Its tools also read a real public pull request. Posting on the real GitHub, private repositories and delivery to Slack or WhatsApp weren't tried.

## Make it yours

Installed, it lives in `~/catalex-agents/pr-watcher`. Edit `CLAUDE.md` there to change how it behaves. Get
newer versions with `connect.sh pr-watcher --update`, which keeps a backup of your file.
