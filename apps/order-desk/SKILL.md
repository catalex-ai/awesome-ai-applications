---
name: order-desk
description: Set up Order Desk and connect it to WhatsApp, Slack, Google Chat or a web link through CatalEx. Takes orders in chat from your own price list, keeps stock, and gives you a sheet for the day. Use when someone wants to install, connect or change it.
---

# Set up Order Desk

Takes orders in chat from your own price list, keeps stock, and gives you a sheet for the day.

You do the setup. Use plain words, one question at a time, and keep commands and IDs to yourself.

1. Ask what they'll need at hand: the currency, what customers may be told about delivery and hours, how customers pay, and the price list as a CSV. They give it to the agent later, in chat.
2. **Get a yes.** Tell them what it will be able to do: show your catalogue, take orders and keep stock, tell you about orders, and send customers updates you approve. It can't take payments or open the terminal or the web.
   Everything else is refused. It runs on this Mac, and CatalEx Cloud carries the messages.
3. **Install it** once they agree. Allow 10 minutes: the first time, a Google sign-in for CatalEx opens in
   their browser. Tell them before you start.

   ```bash
   curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- order-desk --allow
   ```

   In a copy of the repository, run `./connect.sh order-desk --allow` instead. It ends with a real reply from the agent,
   its ID, an owner code, and exit code 3, which means it's waiting for the next answer. Show them the reply.
4. **Ask: "Do you want to connect it to a platform?"** List them all, best one first:
   - **WhatsApp (recommended):** WhatsApp Business lets anyone order from your business number and needs a Meta account. With your own number, it answers the people you pick: one code to scan, experimental.
   - **Web link:** anyone with the link can order in a browser.
   - **Slack** or **Google Chat:** for your own side, to hear about orders. It answers only you there.
   - **Only the CatalEx app for now:** just you.
5. **Connect it** by following https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/CONNECT.md.
   Read that page before you start. For WhatsApp Business, follow https://docs.catalex.co/channels/whatsapp.md instead, and explain the
   24-hour rule below first. Suggest a daily limit when strangers can write to it.
6. **Make them the owner.** Give them the owner code and ask them to send it to the agent from their own chat, on the platform where they
   want to be told things. It works once. Never put it where a customer could see it.
7. **Finish** with something to try: send the price list, then order something from another chat.

## Limits to mention

- **WhatsApp Business:** more than 24 hours after a person's last message, it can only write to them through a template approved by Meta.
  Without one the message waits until they write. That includes the owner. Register one with
  `catalex accounts template set ACCOUNT_ID --name TEMPLATE --language en`.
- It takes no payments. It shows your payment words, and you tell it what was paid.
- Stock in the CSV means what can still be sold, without what open orders already took. A new CSV replaces the old list.
- Prices have at most two decimals, in one currency. No tax, delivery charge or discounts: add a delivery item to the list if you need one.
- Customers on a web link can't be written to later, and see their order only from the same browser.
- One chat can have three open orders. Fake orders are possible, so accept an order before you prepare it.

## Later

Its folder is `~/catalex-agents/order-desk`. Change how it talks in `CLAUDE.md` there, leaving the CatalEx blocks
alone. For another owner chat, get a new code with `python3 ~/catalex-agents/order-desk/kit/clock.py owner-code`.
Never widen what it can do without asking.
