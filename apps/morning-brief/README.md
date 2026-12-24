# Morning Brief

One short message every morning with your day in it: calendar, weather, things to do, birthdays and the news you care about.

It reads like a note from a friend who has already looked at the calendar, the sky and the papers. You choose what's in it by
chatting. If a source can't be reached, it says so and leaves it out. There's an evening wrap-up too, if you want one, and
each person who uses it has their own.

## Things to say

- "I live in Pune, send it at 7:15"
- "add my calendar"
- "more about space, less about politics"
- "Ravi's birthday is 27 December"
- "pay the electricity bill today"
- "wrap up my day at 9 in the evening"

## Set it up

You need a Mac with an Apple chip and [Claude Code](https://claude.com/claude-code). Tell Claude Code:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/morning-brief/SKILL.md
> and set it up for me.

Or run one command:

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/connect.sh | sh -s -- morning-brief
```

It says what the agent may do, asks for your OK, installs [CatalEx](https://docs.catalex.co) if it's missing, checks
a real reply, then asks where you want to use it.

## What it can use

| Part | Where it comes from | What you do |
| --- | --- | --- |
| Calendar | A private calendar link in ICS format, from Google, Outlook or Apple | Send it the link, in a private chat |
| Weather | [Open-Meteo](https://open-meteo.com), free, no key | Say your town |
| News | A Bing news search for each topic, or any RSS or Atom feed | Name topics or send a feed's link |
| Things to do, reminders, birthdays | What you tell it | Just say it |
| Google calendar and important unread email | Your own Google key, for the owner only | Optional, below |

To connect Google, make an OAuth client of the type "Desktop app" in [Google Cloud](https://console.cloud.google.com) with the Calendar and Gmail
APIs enabled, then run `python3 kit/google.py setup KEY.json` in `~/catalex-agents/morning-brief`, and send the agent the owner code once in your own private chat.
It asks for both permissions together: reading events on calendars you own, and who your emails are from and their subjects, never what they say.

## Where it works

Best on **WhatsApp Personal**, for you and the people you choose. On Slack and Google Chat it answers only the person who connected it.
Scheduled messages don't arrive in the CatalEx app, so there you ask for your brief. On WhatsApp Business they arrive only within 24 hours of the person's last message.

[The connection guide](../../CONNECT.md) has the steps. Your Mac needs to be on for it to answer.

## What it can touch

- Keeps each person's settings, tasks and birthdays apart, in one file on your Mac. Calendar links go in the Mac's Keychain, and no tool ever shows one again.
- Opens only public https links that people give it, never addresses on your own network.
- Only reads. It can't change a calendar or send, open or mark an email.
- "Forget me" erases everything kept for that chat.
- Nothing else. Anything not listed is refused, and your own connected accounts aren't loaded.
- The agent runs on your Mac through your Claude account. CatalEx Cloud carries the messages.

## Limits

- The AI writes the message from the facts it is given and is told to add nothing. Follow the link before you rely on a story.
- News searches are in English, and are for personal, non-commercial use under Bing's terms. So is Open-Meteo's free service.
- Some unusual repeating events can't be read. It says how many it left out.
- A shared calendar link can lag: Google may take hours to update it.
- One time for the morning message, on the days you pick.
- The Mac has to be awake. A message is sent up to 3 hours late, then skipped.

## What was tried

Setting it up by chat and asking for the day's brief were tried in CatalEx's own chat, with real weather, real news and a public holiday calendar. The evening wrap-up, the scheduled messages, a calendar that can't be reached, a planted instruction in a news feed and a second person asking for the first one's calendar were tried with Claude Code directly, with made-up calendar and feed files. The unit tests cover the calendar rules and the rest. Google, a private calendar link and delivery to WhatsApp or Slack were not tested.

## Make it yours

Installed, it lives in `~/catalex-agents/morning-brief`. Edit `CLAUDE.md` there to change how it talks. Get newer versions with
`connect.sh morning-brief --update`, which keeps your data and a backup of that file. The tests run with
`python3 -m unittest discover -s apps/morning-brief/tests`.
