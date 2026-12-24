# Incident Helper

Takes an alert, checks recent changes, logs and past incidents, and gives a likely cause with proof and what to check next. For small teams where whoever sees the alert first has to work it out.

Paste an alert and it looks at what landed just before, which errors are new in the logs, and whether you've seen this before. You get the likely cause, how sure it is, the evidence and what to check next. It keeps the timeline while you work, and drafts the write-up when it's over. It never runs a fix.

## Things to say

- "ALERT api: checkout errors at 60%, since 09:52"
- "we changed the DNS provider at 9"
- "rolled back at 10:40, errors stopped"
- "draft the write-up"
- "have we seen this before?"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/incident-helper/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- incident-helper --repo ~/code/my-project
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it. It also prints an owner code: send it to the agent once, from
your own chat, so it knows you.

Then say which logs it may read, and connect Slack if your alerts arrive there:

```bash
cd ~/catalex-agents/incident-helper
python3 logs.py allow /path/to/logs
python3 kit/slack.py setup
```

## Where it works

Best on **Slack**: alerts already arrive there, and it can read your alerts channel. There it answers only you, the person who connected it. It also works on the other
platforms in [the connection guide](../../CONNECT.md). Messages at set times arrive only on Slack, WhatsApp or Google Chat, not in the CatalEx app.

Your Mac needs to be on for it to answer.

## What it can touch

- It works from a private copy of the repository in its own folder. New commits come from your folder and from the repository's own remote, with the access git already has on this Mac. Your files, branches and remote are never changed, and nothing in the repository is run.
- Reads only the log files and folders you allow with a command on your Mac, `.gz` files too, and log files you attach in the chat. Nobody can allow more from a chat.
- If you connect it, reads one Slack alerts channel through a small Slack app of your own. It can't post there.
- Passwords, keys and tokens are blanked out by pattern before the agent sees a file or log. Patterns miss some, so keep real secrets out of code and logs anyway. An alert you paste reaches the agent as you typed it.
- Has no tool that runs, restarts or changes anything.
- Only you, and chats you gave an owner code, get answers. This is enforced in its tools, not by asking it nicely. A group or thread counts as one chat, so confirming there lets everybody in it use the agent.
- Nothing else. Anything not listed is refused, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## How it works

- Every piece of evidence is looked up before it is saved: the commit, the log line or the earlier incident must exist.
- It can't say "high confidence" without two different kinds of proof beyond the alert.
- Write-ups are saved as drafts in `data/write-ups`, each as a new file.

## Limits

- It reads files on this Mac. It doesn't connect to Datadog, CloudWatch or a server; copy or sync the logs here, or attach them.
- It knows deploys from git tags and from what you tell it. Otherwise it goes by when commits landed.
- It looks for Slack alerts at set times, every 30 minutes at most and up to 24 times a day. It is no replacement for your pager.
- Log times without a time zone are read in your Mac's time zone.
- Customer names, emails and addresses in logs aren't removed, only secrets.
- Very large logs are read for 25 seconds, then it says it stopped and asks for a shorter time.

## What was tried

The tests use made-up logs, a small repository and a pretend Slack. In the CatalEx app it was given a sample outage, a log with a password in it and a log line that tried to give it orders, and drafted the write-up. With Claude Code directly, outside CatalEx, it read an attached log and refused someone who wasn't the owner. A real Slack workspace and looking for alerts at set times weren't tried.

## Make it yours

Installed, it lives in `~/catalex-agents/incident-helper`. Edit `CLAUDE.md` there to change how it behaves. Get
newer versions with `connect.sh incident-helper --update`, which keeps a backup of your file.
