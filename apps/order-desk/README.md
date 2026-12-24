# Order Desk

Takes orders in chat from your own price list, keeps stock, and gives you a sheet for the day. For a small shop, bakery or home business that takes orders by message.

Load your items from a CSV file. A customer says what they want, it reads back every line and the total, and places the order when they say yes. A small program does the sums and the stock, not the AI, so totals are exact and the last cake is sold once. You hear about each order, move it on, and get a sheet of what to prepare.

## Things to say

Customers:

- "two green teas and a mug, please"
- "where is my order?"
- "cancel it"

You:

- "load this as my catalogue" with a CSV file
- "order 12 is ready, tell them to collect after 4"
- "the mug is back, 6 of them"
- "today's sheet"
- "send me the day sheet at 18:00"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/order-desk/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- order-desk
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks a real reply,
then asks where you want to use it. It prints an **owner code**. Send that code to the agent once, from your own chat. From then on
that chat is yours, and everyone else is a customer.

## The price list

```csv
name,option,price,stock,about
Tin of tea,Green,12.50,20,Loose leaf
Tin of tea,Black,11.00,8,Assam
Gift card,,20.00,,
```

Only `name` and `price` are needed. An empty stock means always available. If one line is wrong, nothing changes and it tells you which.

## Where it works

Best on **WhatsApp**, where people already send orders. A **web link** also works. Slack and Google Chat are for your side only: the agent answers just the person who connected it there. The
[connection guide](../../CONNECT.md) covers each platform. Notices to you go to the chat where you sent the owner code, and need it to
be on WhatsApp, Slack or Google Chat; they can't be pushed into the CatalEx app.

Your Mac needs to be on for it to answer and to send. A planned message can go out up to three hours late if the Mac was asleep; after
that it isn't sent. Ask "did anything not arrive?" to see those.

## WhatsApp Business and the 24-hour rule

WhatsApp lets a business write freely only within 24 hours of the person's last message. After that it needs a message
template that Meta has approved. This is about the WhatsApp Business platform only; your own number on WhatsApp Personal doesn't
have this rule.

Here that matters when an order is ready days after it was placed: "ready to collect" waits until the customer writes.

Without a template, CatalEx holds a message that comes too late and sends it when the person next writes. It can't be taken back
once it is held. To reach people after 24 hours, get a template approved in Meta with exactly one variable for the text, and
register it: `catalex accounts template set ACCOUNT_ID --name agent_message --language en`. The
[CatalEx WhatsApp guide](https://docs.catalex.co/channels/whatsapp) has the steps. Meta may charge for templates, and you need
the person's agreement to write to them.

The rule covers you too. If your own chat with the agent is on that business number, notices to you wait once you've been silent
for 24 hours. Connect your own chat somewhere else, such as Slack or Google Chat, or register the template.

## What it can touch

- Keeps items, stock and orders, with names and addresses people give, in one file on your Mac.
- Reads a CSV file only when you attach it.
- Sends a customer an update only after you approve its exact words.
- Nothing else. File tools, the terminal and the web are off, and your own connected accounts, such as Gmail, aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

**Kept by code, not by asking the AI nicely:** Each customer can see and cancel only orders from their own chat, and cancel only until you accept them. Prices come from your list, whatever a customer claims. Stock is taken when the order is placed, in one step, so two people can't get the same last item. An order placed twice counts once.

## Limits

- It takes no payments. It shows your payment words, and you tell it what was paid.
- Stock in the CSV means what can still be sold, without what open orders already took. A new CSV replaces the old list.
- Prices have at most two decimals, in one currency. No tax, delivery charge or discounts: add a delivery item to the list if you need one.
- Customers on a web link can't be written to later, and see their order only from the same browser.
- One chat can have three open orders. Fake orders are possible, so accept an order before you prepare it.
- Everyone in a group chat counts as one person to it. Use it in private chats.

## What was tested

**Tried in CatalEx's own chat:** a CSV file as an attachment, an order with its exact total, the last item selling out, a stranger asking for someone else's order, a note asking for a discount, a cancellation, and the scheduled day sheet.

**Tried with Claude Code directly, with the same tools and permissions but without CatalEx:** marking an order ready, approving the message about it, a stand-in for delivery that held it, asking what didn't arrive, the customer reading that message on asking, a note asking for a free order, and the scheduled day sheet. Six customers buying the last two items at once is an automated test.

Automated tests cover the rules above with a stand-in for CatalEx. Delivery through WhatsApp, Slack, Google Chat and web
links was not tested.

## Make it yours

Installed, it lives in `~/catalex-agents/order-desk`. Edit `CLAUDE.md` there to change how it talks. Get newer versions with
`connect.sh order-desk --update`, which keeps a backup of your file and leaves your data alone.
