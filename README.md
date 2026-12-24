# Awesome AI Applications

**AI agents for work and everyday life, on the apps you already use.**

Pick one, give Claude Code one prompt, and talk to it from WhatsApp, Slack, Google Chat, a web link or
the CatalEx app. Each app has its own README with what it does, what it can touch and its limits.

## Teams

For work that involves several people.

| App | What it is and what it does | Best on |
|---|---|---|
| [**Standup Collector**](apps/standup-collector/README.md) | Runs your team's stand-up in writing, so nobody has to join a call. It messages each person on Slack, reminds them once, then posts one summary with blockers first and who hasn't replied. The next day it asks about blockers that are still open. It also works in a WhatsApp group. | Slack |
| [**Status Update**](apps/status-update/README.md) | Keeps every project's owner, status, next step and date from the messages people send. It asks project owners on Slack before the update is due, then drafts one for your team, leadership or customers, showing what changed and what has gone stale. It posts after your yes. | Slack |
| [**Meeting Follow-up**](apps/meeting-follow-up/README.md) | Send it your notes or a transcript and it lists the decisions and who agreed to do what by when. Once you've checked the list, it sends people their actions on Slack, reminds them when they're due, takes "done 4" as an answer and tells you what's still open. | Slack |
| [**Company Brain**](apps/company-brain/README.md) | Your company's memory, by text. It reads the folders and Slack channels you choose, keeps itself up to date, and answers with the source, date and link. It logs what was decided and why, points out when two documents disagree, and says when it doesn't know. | WhatsApp |
| [**Office Twin**](apps/office-twin/README.md) | An assistant that answers colleagues for you, from facts you approved, and always says it isn't you. When it's unsure, or the question is about money, promises or personal matters, it asks you first with a suggested reply. It remembers the answers you approve. | WhatsApp |
| [**Slack Chief of Staff**](apps/slack-chief-of-staff/README.md) | Looks after your Slack. It tells you who needs a reply, what changed in your channels, what you promised and who you're waiting on, with links. It finds answers in old messages and drafts replies, and posts them as you only after you approve the words. | WhatsApp |
| [**Approval Desk**](apps/approval-desk/README.md) | People ask for leave, expenses or purchases in chat. It asks for what's missing, checks your rules and sends the request to the right approver, who answers "approve 12". It tells the person, nudges slow approvers and keeps a log you can export. | WhatsApp |

## Customers

Your number or link answers, and you stay in charge from your own chat.

| App | What it is and what it does | Best on |
|---|---|---|
| [**Support Desk**](apps/support-desk/README.md) | Answers customers from your own documents and never makes up a policy. When the documents don't cover something, or someone is upset, it opens a ticket and asks you, then passes on the answer you approve. It also shows you common questions and what your documents are missing. | Web link |
| [**Lead Catcher**](apps/lead-catcher/README.md) | Greets people who enquire, answers the basics and asks the few questions you care about. It scores each enquiry by your own rules and tells you about good ones at once. Follow-ups go out in words you approved and stop when someone says stop. | WhatsApp |
| [**Order Desk**](apps/order-desk/README.md) | Takes orders in chat from your price list. It works out exact totals, confirms before placing the order and never sells the last item twice. Customers can check or cancel their own orders, and you get a sheet of the day's orders. It doesn't take payments. | WhatsApp |
| [**Payment Chaser**](apps/payment-chaser/README.md) | Keeps track of who owes you and sends polite reminders in words and on dates you approved. It stops as soon as someone says they've paid, disputes the invoice or asks it to stop, and it notes part payments and promises. Each customer sees only their own invoices. | WhatsApp |
| [**Appointments**](apps/appointments/README.md) | Turns your WhatsApp number into a booking desk for a salon, clinic, tutor or studio. Customers book, move and cancel their own appointments and get reminders. You run the day by chat or on a calendar page, and can move everyone if your plans change. | WhatsApp |

## Friends and groups

| App | What it is and what it does | Best on |
|---|---|---|
| [**Group Memory**](apps/group-memory/README.md) | The member of your WhatsApp group who remembers everything: plans, decisions, shared lists, dates and who said they'd do what. Mention it and ask "what did I miss?", or have it remind the group. Anyone in the group can have something forgotten. | WhatsApp |
| [**Event Host**](apps/event-host/README.md) | Looks after the guests for a party, meetup or offsite. It answers their questions, takes RSVPs with plus-ones and food needs, and runs a waiting list when you're full. Ask it for the headcount any time. Changes go out to guests after you approve the words. | WhatsApp |
| [**Trip Planner**](apps/trip-planner/README.md) | Tell it where, when and what you like, alone or in the group chat. It builds days that make sense on a map, checks opening hours and prices online, and remembers the plan, so you can change it when it rains or a flight is late. | WhatsApp |
| [**Digital Twin**](apps/digital-twin/README.md) | A version of you that can answer people when you're busy. You feed it your CV, notes and corrections, and choose which facts each audience may hear, so friends and colleagues get different twins. It lives on your computer. | WhatsApp |
| [**Talk Funny**](apps/talk-funny/README.md) | The funny one in the group chat. Quote a message and say "reply to this" or "roast Rohan", and it answers with one punchy line made from their own words, in the voice of a character with an enormous ego. | WhatsApp |

## Code and data

| App | What it is and what it does | Best on |
|---|---|---|
| [**Project Brain**](apps/project-brain/README.md) | Knows your codebase and keeps up with every new commit. Ask "where do we retry payments, and why?" or "what changed since Monday?" and it answers with the file, line and commit. It remembers decisions and gotchas, and marks a note out of date when the code behind it changes. | Slack |
| [**PR Watcher**](apps/pr-watcher/README.md) | Checks GitHub for new and updated pull requests at the times you set. It reviews each version once, then messages you the real problems and who is waiting on whom. It comments on GitHub only after you approve the exact text. | Slack |
| [**Incident Helper**](apps/incident-helper/README.md) | Paste an alert and it checks recent changes, the logs you allow and past incidents. You get a likely cause with the evidence, how sure it is and what to check next. It keeps the timeline and drafts the write-up afterwards, and it never runs a fix itself. | Slack |
| [**Release Writer**](apps/release-writer/README.md) | Turns everything merged since your last release into release notes and a plain update for customers, with a source for every line. It leaves out internal work, asks about anything unclear and remembers how you like them written. | Slack |
| [**Code Reviewer**](apps/code-reviewer/README.md) | Point it at a branch, a diff or a public pull request and it reads the change along with the code around it. You get only the problems that would really break something, worst first, each with the file, the line and a fix. It can't change your code. | Slack |
| [**Repo Engineer**](apps/repo-engineer/README.md) | Describe a bug or a small feature in chat and it does the work in its own copy of your project. It finds the cause, changes the code, runs your tests and hands you a branch to look at. Nothing is merged or pushed without you. | Slack |
| [**Metrics Desk**](apps/metrics-desk/README.md) | Ask your SQLite or PostgreSQL database a question in plain words. You say once what "active customer" means, and every answer uses that and shows its dates. It can send regular reports and warn you when a number crosses a line. It can only read, and only the tables you choose. | Slack |
| [**Data Analyst**](apps/data-analyst/README.md) | Send a CSV and ask a question in plain words, such as which region grew most. It checks the file for gaps, runs a real query instead of guessing the sums, and answers with the number, a chart when it helps, and how it got there. | Slack |
| [**Research Desk**](apps/research-desk/README.md) | For questions that would take you ten browser tabs. It reads several real sources, compares them and gives you a short answer with links. It tells you where the sources disagree and what is still uncertain. | Slack |

## Your day

| App | What it is and what it does | Best on |
|---|---|---|
| [**Morning Brief**](apps/morning-brief/README.md) | One short message every morning with your calendar, the weather, your tasks, birthdays and news on topics you pick. Set it up by chatting, and add an evening wrap-up if you like. If something can't be loaded it says so instead of guessing. | WhatsApp |
| [**Calendar Manager**](apps/calendar-manager/README.md) | Your Google Calendar by chat. See your week, spot clashes, find a free hour and protect time to focus. It adds, moves or cancels something only after you say yes to the exact change. Others can ask it when you're free without seeing what you're doing. | WhatsApp |
| [**Task Planner**](apps/task-planner/README.md) | Text it tasks as they come up and it keeps the list straight. Say you have 40 minutes and it picks what to do next from your deadlines, or turns a messy tomorrow into a plan you can finish. Each person's list stays private. | WhatsApp |
| [**Life Admin**](apps/life-admin/README.md) | Remembers what expires, renews or needs a service: passport, insurance, warranties, subscriptions, the car. Tell it, or send a photo or PDF, and it checks the dates with you, reminds you in good time and adds up what it all costs a year. | WhatsApp |
| [**Money Diary**](apps/money-diary/README.md) | Text "lunch 12, bus 2.80" and it's saved. Ask how the month looks and you get totals by category against your budgets. A small program does the adding, so the numbers are right, and you can fix a mistake by just saying so. | WhatsApp |
| [**Meal Planner**](apps/meal-planner/README.md) | Send what's in the fridge, in words or a photo, and get one dinner you'd really cook. It also plans the week, reuses ingredients, writes the shopping list by aisle and remembers what your household won't eat. | WhatsApp |
| [**Fine Print**](apps/fine-print/README.md) | Forward a lease, a contract or a policy before you sign it. It explains in plain words what you're agreeing to, quotes the clauses that could cost you, and suggests what to ask for. It can also write the email asking for the change. | WhatsApp |
| [**Drive Detox**](apps/drive-detox/README.md) | Finds what is filling up your computer or Google Drive: large files, duplicates and things you forgot about. You get a cleanup plan to go through yourself. It never deletes, moves or renames anything. | CatalEx app |

## Learning and making

| App | What it is and what it does | Best on |
|---|---|---|
| [**Study Buddy**](apps/study-buddy/README.md) | Send your notes or name a topic and it explains until it makes sense. It quizzes you one question at a time, remembers what you got wrong and brings it back later. Give it an exam date and it makes a study plan. | WhatsApp |
| [**Interview Coach**](apps/interview-coach/README.md) | Send the job advert and your CV for a mock interview by chat. It asks what this interviewer would ask, one question at a time, and pushes back like a real one. Then it tells you what landed and what to say instead. | WhatsApp |
| [**Book Coach**](apps/book-coach/README.md) | A writing partner that remembers your book: people, places, timeline and what you promised the reader. It helps when a scene won't move, reads your pages and says honestly what works, and keeps count of your words. | WhatsApp |

**On Slack and Google Chat, an agent answers only the person who connected it.** The team apps reach your
colleagues through a small Slack app of your own, which their setup walks you through. For several people
talking to one agent, use a WhatsApp group or a web link.

## Start

Open the app you want and copy its prompt into Claude Code. You need a Mac with an Apple chip.
[CONNECT.md](CONNECT.md) compares the platforms and explains how to connect each one.

## More

- [Add an app](CONTRIBUTING.md), with the [shared kit](kit/README.md) for storage, reminders, Slack and Google
- [Security](SECURITY.md)
- [MIT license](LICENSE)
