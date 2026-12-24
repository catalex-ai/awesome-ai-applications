---
name: incident-helper
description: Set up Incident Helper and connect it to Slack, WhatsApp, Google Chat or a web link through CatalEx. Takes an alert, looks at recent commits and deploys, allowed logs and past incidents, gives a likely cause with evidence and confidence, keeps a timeline and drafts the post-incident write-up. Use when someone wants to install, connect or change it.
---

# Set up Incident Helper

Takes an alert, checks recent changes, logs and past incidents, and gives a likely cause with proof and what to check next.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. Ask which git repository it should work on, and check the folder exists.
2. **Get a yes.** Tell them what it will be able to do: read the repository they choose through its own copy, fetch new commits with the access git already has on this Mac, read the logs they allow, read one Slack alerts channel if they connect it, and keep records of incidents. It never runs a fix.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
3. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- incident-helper --repo ~/code/my-project --allow
   ```

   In a copy of the repository, run `./connect.sh incident-helper --repo ~/code/my-project --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
4. **Ask which log file or folder it may read**, and allow only that:

   ```bash
   cd ~/catalex-agents/incident-helper && python3 logs.py allow /path/to/logs
   ```
5. **If alerts arrive in Slack**, they run `python3 kit/slack.py setup` in that folder themselves and paste the key there, never in a chat. Then they invite the new app to the alerts channel and send the agent the channel's link.
6. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **Slack (recommended):** they message it or tag it in a thread. It answers only the person who connected it.
   - **WhatsApp:** they message their own number and it answers there. One code to scan. Experimental.
   - **Google Chat:** the same as Slack, on Google Workspace. It answers only the person who connected it.
   - **Web link:** a chat in a browser. Others who open it get no answers without an owner code.
   - **Only the CatalEx app for now:** just them. Messages at set times do not arrive there.
7. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start.
8. **Give them the owner code.** They send it to the agent once, from the chat they will use. It works one time. For another chat,
   `python3 kit/clock.py owner-code` in its folder prints a new one. In a group or thread, everyone there could then use the agent.
9. **Finish** with where to reach it and something to try: "paste a recent alert and ask what happened".

## Limits to mention

- It reads files on this Mac. It doesn't connect to Datadog, CloudWatch or a server; copy or sync the logs here, or attach them.
- It knows deploys from git tags and from what you tell it. Otherwise it goes by when commits landed.
- It looks for Slack alerts at set times, every 30 minutes at most and up to 24 times a day. It is no replacement for your pager.
- Log times without a time zone are read in your Mac's time zone.

## Later

Its folder is `~/catalex-agents/incident-helper`. Change how it behaves in `CLAUDE.md` there, leaving the CatalEx blocks
alone. Never widen what it can do without asking.
