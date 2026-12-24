---
name: payment-chaser
description: Set up Payment Chaser and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Keeps track of who owes you and reminds them politely, in words you approved. Use when someone wants to install, connect or change it.
---

# Set up Payment Chaser

Keeps track of who owes you and reminds them politely, in words you approved.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. Ask what they'll need at hand: the currency, how customers should pay (exact words, with account details), and the open invoices. They give it to the agent later, in chat.
2. **Get a yes.** Tell them what it will be able to do: keep your list of invoices, show each customer their own, and send them reminders you approve. It can't take payments or open the terminal or the web.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
3. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- payment-chaser --allow
   ```

   In a copy of the repository, run `./connect.sh payment-chaser --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
4. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** with your own number, it answers the people you pick: one code to scan, experimental. A WhatsApp Business number needs a Meta account and an approved template for reminders.
   - **Slack** or **Google Chat:** for your own side, to hear who paid. It answers only you there.
   - **Web link:** customers can look up their invoices, but reminders can't reach them there.
   - **Only the CatalEx app for now:** just you.
5. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start. For WhatsApp Business, follow https://docs.catalex.co/channels/whatsapp.md instead, and explain the
   24-hour rule below first. Suggest a daily limit when strangers can write to it.
6. **Make them the owner.** Give them the owner code and ask them to send it to the agent from their own chat, on the platform where they
   want to be told things. It works once. Never put it where a customer could see it.
7. **Finish** with something to try: add an invoice for yourself, connect a second chat with its code, and look at it from there.

## Limits to mention

- **WhatsApp Business:** more than 24 hours after a person's last message, it can only write to them through a template approved by Meta.
  Without one the message waits until they write. That includes the owner. Register one with
  `catalex accounts template set ACCOUNT_ID --name TEMPLATE --language en`.
- It refuses reminders with common words for threats and legal steps. That list is short and in English, so read what you approve.
- It can't see your bank account. You tell it what arrived.
- The code can't tell a group from a private chat, so it relies on the person's word when they connect. On WhatsApp Personal, add only single people to this agent, never groups.
- It doesn't add interest or fees, and doesn't replace advice on collecting debts. Rules on when and how you may remind people differ by country.
- Hours follow the time zone of your Mac, not of the person. A web link isn't suitable: people there can't be written to.

## Later

Its folder is `~/catalex-agents/payment-chaser`. Change how it talks in `CLAUDE.md` there, leaving the CatalEx blocks
alone. For another owner chat, get a new code with `python3 ~/catalex-agents/payment-chaser/kit/clock.py owner-code`.
Never widen what it can do without asking.
