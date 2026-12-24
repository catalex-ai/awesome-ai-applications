# Awesome AI Applications

**Small AI workflows. Real everyday outcomes.**

An open-source collection of practical AI workflows for everyday life and work.
Each app is something you hand to Claude Code or Codex: it sets itself up, asks
you a few plain questions, and then does one job well, with clear limits on what
it is allowed to touch.

| App | What you get | Status |
|---|---|---|
| [Doctor Appointment](apps/appointments/README.md) | Two chat assistants for a clinic: a **Patient Assistant** that books, moves and cancels a patient's own appointments, and a **Doctor Assistant** that runs the day's schedule, blocks time and sets hours, either as set appointment times or as a number of patients per day. Bookings live in Google Calendar + Sheets or on your computer. | Works with two test patients (Patient A and B). Real-patient use is blocked until identity and OS-level isolation are verified. |
| [Drive Detox](apps/drive-detox/README.md) | A read-only audit of a folder or Google Drive: biggest files, stale files, duplicate groups, and a cleanup plan you approve before anything moves. | Local folders work out of the box. Drive needs a `drive.readonly` token or your own MCP connection. |
| [Digital Twin](apps/digital-twin/README.md) | A personal brain on your computer with two agents: a **Twin Manager** you talk to (it reads your CV or notes, splits them into facts, asks which audience may know which type of information) and a **Twin** that answers other people as you, only from what you allowed. | Works end to end on Haiku. Evals: answers what the documents state, no leaks to the professional persona, no contact details or secrets stored ([report](apps/digital-twin/evals/REPORT.md)). |
| [Talk Funny](apps/talk-funny/SKILL.md) | One skill file that turns an agent into the funny one in the chat: tag messages and say "reply to this" or "roast Rohan", and it sends back one punchy line that mocks them a little, built from their own words, in the voice of a big-ego character who runs the chat. Always light; length follows the request. | Single `SKILL.md`, no tools. Built on humour research (benign violation), Joe Toplyn's late-night joke method, the Digital Twin's humour rules and the owner's funny/not-funny ratings; hill-climbed with a blind Opus judge. |

## Doctor Appointment

Give Claude Code or Codex this prompt in the folder where you want the assistants:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/appointments/SKILL.md
> and set up the Doctor Assistant here.

It downloads the tested tools, asks for your clinic's name, hours, how you take
bookings and where to keep them, and tells you how to open both assistants. You
don't run any commands. The [guide](apps/appointments/README.md) covers
what each assistant does, Google setup, permissions and the test suites.

## Drive Detox

Not technical? Start with the [walkthrough](apps/drive-detox/WALKTHROUGH.md).
Otherwise:

```bash
git clone https://github.com/catalex-ai/awesome-ai-applications.git
cd awesome-ai-applications
apps/drive-detox/install.sh
```

This installs Drive Detox into `~/drive-detox` with its read-only guard, checks
the guard works, and tells you the two steps left. Then just ask, for example
"clean up my Downloads folder", and the skill runs itself. By hand it's one
command:

```bash
python3 apps/drive-detox/scripts/detox.py --target ~/Downloads
```

## Digital Twin

Give Claude Code or Codex this prompt in the folder where you want it:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/digital-twin/SKILL.md
> and set up the Digital Twin here.

Or run one script yourself:

```bash
git clone https://github.com/catalex-ai/awesome-ai-applications.git
cd awesome-ai-applications/apps/digital-twin
./setup.sh
```

Then run `claude` inside `manager-agent/` (you) or `twin-agent/` (other people).
Each loads its own tools. Everything stays on your computer. The
[guide](apps/digital-twin/README.md) covers personas, privacy settings and the
evals.

## Talk Funny

Give an agent (for example a CatalEx agent) the
[skill file](apps/talk-funny/SKILL.md) as its instructions. Then tag messages
and say "reply to Priya", "roast Rohan" or "make this funnier". The agent's
answer is the message itself, ready to post.

Run the agent on Opus, with extended thinking on if your setup allows it. In
blind tests the skill landed a real laugh several times as often on Opus as on
Sonnet, and thinking helped a little more on Opus.

## Reach it through CatalEx

To talk to this agent from chats such as CatalEx, Slack, WhatsApp or Google
Chat, tell the agent: "Read https://docs.catalex.co/agents/add-an-agent.md and
onboard yourself onto CatalEx". It installs the `catalex` command if it is
missing ([agent setup](https://docs.catalex.co/getting-started/agent-setup.md)),
and `catalex --help` covers the rest.

## Principles

- **Outcome-first:** solve real problems.
- **Reusable:** workflows are easy to inspect and adapt.
- **Transparent:** requirements, limitations and permissions are documented.
- **Safe by default:** least privilege; nothing changes without your say-so.
- **Testable:** examples and tests wherever practical.

## Add an app

Each app is a standalone folder under [apps/](apps/README.md), with its own setup, docs, tests and
evals. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. See [LICENSE](LICENSE).
