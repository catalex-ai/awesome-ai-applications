# Connect an agent to WhatsApp, Slack and more

Every app here can be reached through [CatalEx](https://docs.catalex.co). The agent runs on your Mac, and
CatalEx carries messages between it and the places people already talk. The Mac has to be on.

| Platform | Who can reach it | What you do | Good for |
|---|---|---|---|
| **WhatsApp** (your own number, experimental) | You, and the people and groups you choose | Scan one code | Friends, family, yourself |
| **WhatsApp Business** (a company number) | Any customer who writes to it | Connect the number through Meta | Support, orders, bookings |
| **Slack** | Only you, the person who connected it | Create a Slack app from a link, paste two secrets, click Allow | Your own work, and threads you tag it in |
| **Google Chat** | Only you, the person who connected it | A few steps in Google Cloud, with two key files | The same, on Google Workspace |
| **Web link** | Anyone with the link | Nothing | Letting someone try it |
| **CatalEx app** | Just you | Nothing; it's always there | Testing, private use |

**Working with a team on Slack.** Colleagues can't message your agent there: they're told only you can use it. Two
things do work. Tag the agent in a thread, and it reads what everyone wrote there. And the team apps, such as
Standup Collector, message colleagues and read their replies through a small Slack app of your own, which their
setup walks you through.

**On WhatsApp Business**, an agent can write first only within 24 hours of the customer's last message. After that
Meta requires an approved template. Telegram, Discord, Teams and phone calls aren't available.

## Do it yourself

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- trip-planner
```

Swap `trip-planner` for any app that has an `agent` folder. It installs the agent, checks that it answers and asks
where to connect it. To add another platform later, open the CatalEx app, then Settings on the agent's tile,
Channels, Add channel.

**In a WhatsApp group**, the agent answers only in groups you allowed, and only when someone mentions you or
replies to you or the agent. **In your own chats**, it answers only people you chose, and stays quiet for 15
minutes after you write there yourself.

## For an AI agent doing the setup

You have the agent's ID from `connect.sh`. The full reference is
https://docs.catalex.co/channels/agent-workflow.md; fetch it with `curl` and follow it for the platform they
picked. In short:

- Give the person one step at a time: what to do, the link, and what to send back. Their sign-ins, approvals and
  secrets are theirs. Never ask for a secret in chat.
- Look for an account you can reuse first: `catalex accounts list`. Moving one from another agent needs their yes.
- Never message a real person to test. The person sends the first message.

**WhatsApp.** Tell them this links CatalEx to their number like WhatsApp Web, that it isn't an official WhatsApp
integration, and that WhatsApp may limit or block a number that uses one. Only after a clear yes:

```bash
catalex channels add --agent AGENT_ID --type whatsapp_personal --new
catalex destinations setup ACCOUNT_ID --whatsapp_personal --action prepare --value risk_acknowledged=true
```

Then they run this themselves, so the code shows in their window (in Claude Code, starting with `!`):
`catalex destinations setup ACCOUNT_ID --whatsapp_personal --action link`. They scan it in WhatsApp: Settings,
Linked devices, Link a device. If a number is already linked, join the agent to it instead, for the people they name:

```bash
catalex channels add --agent AGENT_ID --type whatsapp_personal --account ACCOUNT_ID --entries +15551234567
catalex accounts entries add ACCOUNT_ID --agent AGENT_ID --group "Goa trip"
```

One person or group is answered by one agent. They try it by messaging themselves, or tagging themselves in the group.

**Slack.** `catalex channels add --agent AGENT_ID --type slack --new`, then follow the Slack steps in the
reference. Two secrets go into private files, never into the chat.

**Google Chat.** `catalex channels add --agent AGENT_ID --type googlechat --new`, then the Google Chat steps.

**Web link.** `catalex channels add --agent AGENT_ID --type share_link` prints the address. Suggest a daily limit with it.

**Then suggest, and change only what they agree to:**

- Who can message it. For Repo Engineer, Code Reviewer and Drive Detox, only people they'd let see that code or those files.
- A daily limit when strangers can reach it: `catalex agents limits set AGENT_ID --day 50`.

Finish with `catalex open`, and ask them to send the agent a message on the platform. It's connected when that
gets a reply there; until then, say it's set up but not tested.

## Remove one

Delete the agent in the CatalEx app (Settings, More actions), or run `catalex agents delete AGENT_ID`. Its folder in
`~/catalex-agents` stays until you delete it.
