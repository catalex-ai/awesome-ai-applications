# Doctor Assistant

Two ready-made appointment assistants for a clinic, running on **Claude Code**
with the **Haiku** model only:
a **Patient Assistant** (book, move or cancel your own appointment) and a
**Doctor Assistant** (see the day, book for a patient, block time, change hours).
Bookings are kept either in the clinic's **Google Calendar + Sheets** or on
**this computer**; you choose during setup.

Give your coding assistant this prompt:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/appointments/SKILL.md
> and set up the Doctor Assistant here.

It installs the prebuilt tools, asks a few plain questions (clinic name, hours,
set appointment times or a number of patients per day, where to keep bookings,
and for Google which calendar and spreadsheet) and tells you how to open both
assistants. You do not run any commands. For a number per day, one number is
enough ("10 a day"); a new-patient/follow-up split is optional. Choosing Google
needs a one-time sign-in file (see "Google sign-in file") and one browser
sign-in. The double-click shortcuts always open Claude Code on Haiku: they pass
`--model haiku`, ignore any `ANTHROPIC_MODEL` setting, point the Opus and Sonnet
names at Haiku, and allow only Haiku in `/model`.

Real-patient sign-in is not available yet: the Patient Assistant works with two
test patients, Patient A and Patient B.

## What the assistants do

Both talk like a person at the front desk: short plain messages, a simple
"Shall I book it?" before any change, and nothing happens until you say yes.

**Patient Assistant** (one patient's own appointments only):
- Shows free times and the patient's appointments; books, moves and cancels.
- One appointment a day per patient: asking for a second time that day gets an
  offer to move the existing one instead.
- Books up to a week ahead (the doctor can change this: "let patients book two
  weeks ahead"); later days are refused with the latest days that are open.
- At most 3 appointments in any 7 days (cancelled ones don't count); past
  appointments can't be cancelled or moved. Within 12 hours of the start an
  appointment can't be moved, and cancelling counts like a missed appointment.
  After 2 no-shows or late cancellations within 7 days, the patient is asked to
  call the clinic to book until a week has passed.
- Shows at most 3 times per check, nearest the time asked for, and says only
  "not available" for a taken time; in number-per-day clinics, only whether a
  day has room. After 15 checks in a day the patient is asked to call, so nobody
  can map out how busy the doctor is.
- In number-per-day clinics, talks only in days ("You're booked for Tuesday the
  20th"), never clock times.
- Explains why a time can't be booked (closed, taken, or not one of the clinic's
  set times) and offers the nearest ones.
- Opens with any change the clinic made since the patient last visited ("The
  clinic changed your appointment from Mon 19 Oct, 9:00 am to Tue 20 Oct, 11:00 am.").
- Answers questions about the clinic's hours, address, phone and policies.
- Refuses anything else, including other people's appointments, and never gives
  medical advice (possible emergencies are told to call 112 first).

**Doctor Assistant** (the whole clinic's book):
- Shows any day's schedule with patient labels and blocked time.
- Books for Patient A or B; moves or cancels any appointment; blocks and
  unblocks time, showing any appointments a block overlaps.
- Changes hours, working days, breaks, appointment length, buffer and booking
  mode, and checks for appointments the change would affect.
- In number-per-day mode, shows each day's queue in booking order with times
  (5:00, 5:05, …), reports how full the day is, changes the minutes per patient,
  and asks whether to take more patients when a day fills up.
- Can book a second appointment for a patient on the same day, or beyond the
  patients' booking window or weekly limit, if asked.
- After each clinic day, the next time the doctor uses it, asks who didn't come
  and marks those as no-shows; the doctor can also say "Patient A didn't come
  today" at any time, clear a mark, or excuse a late cancellation. Limits are
  adjustable ("allow 3 no-shows", "let patients cancel up to 6 hours before").
- Syncs and reviews the appointment spreadsheet.

Try: Patient: "What's free on Tuesday?", "Book me Tuesday at 10:20", "Move my
appointment to Friday", "Cancel my appointment". Doctor: "Show tomorrow's
schedule", "Book Patient B Tuesday at 3", "Block Thursday 2 to 4", "Set
appointments to 20 minutes", "From now on, 10 patients a day", "Give each
patient 8 minutes", "On Friday I'll take 15", "Sync the register".

### Things to check after setup

1. Doctor Assistant: "Show tomorrow's schedule".
2. Patient Assistant (Patient A): book a day or time, say yes, then ask for a
   second time the same day; it should offer to move instead of booking twice.
3. Number-per-day clinics: book Patient A and Patient B on the same day, then ask
   the Doctor Assistant for that day. They're listed in booking order, 5 minutes
   apart from opening time; in Google Calendar each is a 5-minute event.
4. Fill a day (or set "on Friday I'll take 1") and book again: the patient is
   offered other days, and the Doctor Assistant's next reply asks whether to take
   more.
5. Cancel one booking: the next booking still goes to the end of the queue.
6. Patient Assistant: ask for a day more than a week away; it should say bookings
   open a week ahead and offer days inside that week.
7. Book three days in one week as Patient A; a fourth is refused until one is
   cancelled.
8. After an appointment time has passed, tell the Doctor Assistant the patient
   didn't come; after two such marks, Patient A is asked to call the clinic.
9. Book Patient A for later today (under 12 hours away), then ask to move it
   (refused) and to cancel it (warned that it counts like a missed appointment).
10. Open the Doctor Assistant after a clinic day with bookings has ended: it asks
    who didn't come.
11. Patient Assistant: ask "what's free tomorrow?"; it offers a few times, not
    the whole day.

### Set times or a number of patients per day

A clinic runs in one of two booking modes, chosen in setup and changeable later
by telling the Doctor Assistant:

- **Set times** (default): patients pick from the clinic's appointment times.
- **Number per day**: no times. The doctor sets how many patients a day takes
  ("10 patients a day"), optionally split into new patients and follow-ups ("6
  new and 4 follow-ups"), and can change one day ("on Thursday I'll take 15").
  Patients book a place on a day, first come first served: each booking takes
  the next 5 minutes on the doctor's calendar (5:00, 5:05, 5:10…, skipping
  breaks and blocked time; the doctor can change the length), so the calendar
  shows the queue in order and nothing overlaps. A cancelled place is not
  refilled. Patients are told only the day. With one total nobody is asked about
  visit type; with a split, returning patients count as follow-ups automatically
  and new patients are asked.
  When a day fills up, the booking that took the last place records an alert in
  `config/doctor-alerts.json` (for a messaging connector to pick up) and the
  Doctor Assistant's next reply asks the doctor whether to take more that day.
  Patients asking for a full day are offered the next days with room.

### Patients hear about clinic changes

Each appointment remembers the time the patient last agreed to. When the clinic
moves, cancels or books an appointment for a patient (through the Doctor
Assistant, or by editing or deleting the event directly in Google Calendar), the
patient's next request to the Patient Assistant first returns only a plain
notice, e.g. "The clinic moved your appointment from Tue 13 Oct, 4:05 pm to
Wed 14 Oct, 10:00 am.", which the assistant tells them before anything else.
Each change is delivered once (`config/notices-seen.json`). There is no
email/SMS: patients learn about it the next time they use the assistant.
Bookings made before this version only report direct deletions until the
doctor first changes them through the assistant.

## Open an assistant

Double-click **Patient Assistant.command** or **Doctor Assistant.command**, or
from a terminal:

```sh
./doctor-assistant/start.sh patient
./doctor-assistant/start.sh doctor
```

Both open Claude Code on Haiku; there is no other model or app option.

The shortcuts only pass the restricted native CLI options below. They do not
install dependencies, sign in to Google or change policy.

## Where bookings are kept

| | Google Calendar + Sheets | This computer |
|---|---|---|
| Good | Phone/Calendar view, spreadsheet register, survives a lost laptop | No sign-in, works offline, private |
| Less good | One-time Google sign-in; each change shows an Approve pop-up | Only on this computer; no spreadsheet |

Only the setup helper (`tools/admin.py`, run by a setup assistant) can choose or
switch. The Patient and Doctor assistants have no tool for it and cannot change
the calendar or spreadsheet. Switching does not copy existing bookings.

```sh
doctor-assistant/.venv/bin/python doctor-assistant/tools/admin.py status
doctor-assistant/.venv/bin/python doctor-assistant/tools/admin.py clinic-settings --set clinic_name="Example Clinic" --set opening=09:00
doctor-assistant/.venv/bin/python doctor-assistant/tools/admin.py use-laptop
doctor-assistant/.venv/bin/python doctor-assistant/tools/admin.py list-calendars [--client PATH]
doctor-assistant/.venv/bin/python doctor-assistant/tools/admin.py google-setup --calendar "Clinic" --new-register "Clinic appointments"
doctor-assistant/.venv/bin/python doctor-assistant/tools/admin.py activate
```

The first `list-calendars --client PATH` opens the browser sign-in and keeps it
in macOS Keychain; `google-setup` and later commands reuse it (pass `--client` to
`google-setup` only if there is no working sign-in). `--register-url LINK` uses an existing
spreadsheet instead of creating one. `activate` reads the chosen calendar and
spreadsheet once and switches both assistants to Google. Google mode is bound to
those two resources: if they change or the sign-in stops working, every request
fails with a clear message and nothing falls back to this computer. Package
updates do not turn Google mode off. `google-revoke` signs out and turns it off.

Each Google write (book, move, cancel, block, settings) needs a click on the
macOS "Doctor Assistant approval" pop-up, which the assistants cannot press.

### Google sign-in file

Needed once per clinic Google account (a publisher-provided client is not shipped):

1. In [Google Cloud Console](https://console.cloud.google.com/), create or pick a
   project and enable **Google Calendar API** and **Google Sheets API**.
2. **Google Auth Platform**: set Branding (app name, support email), Audience
   (Internal if offered, otherwise External and add your account as a test
   user), and Data Access for the three scopes below. With External, click
   **Publish app** on the Audience page: in Testing, Google ends the sign-in
   every 7 days. Google then shows a "hasn't verified this app" screen at
   sign-in; click Advanced, then continue (it's your own app).
3. **Clients** → create client → type **Desktop app** → download the JSON to a
   private folder outside `doctor-assistant/`. Never paste its contents in chat.

Scopes: `calendar.events`, `calendar.readonly`, `spreadsheets`. No Drive or Gmail.
Sign-in uses a browser loopback flow and stores the token only in macOS Keychain
(no plaintext fallback). The doctor signs in once, when setup lists calendars;
the rest of setup reuses it. If the sign-in stops working (an app left in
Testing expires after 7 days), run `google-setup --client PATH` again. If the machine is lost, also remove the app from your
Google Account's third-party connections.

The register has `Appointments` (ID, start/end, status, kind, last seen, issue)
and `Daily Summary` sheets. Calendar is the source of truth; a spreadsheet
failure never undoes a booking. Cancelling removes the event from the calendar
view; the spreadsheet keeps the history. Installs from before 0.4.0 left
cancelled events visible (marked Free), which look booked; remove them once with
`admin.py hide-cancelled`.

# For maintainers

Setup above does not run any of this. Consumers reuse the published results.

## Native permissions

`native-prepare` links an existing Codex login into the two isolated `.codex`
homes without reading it. Without a login, run `CODEX_HOME="$PWD/.codex" codex
login` in each role folder. Claude uses its existing login.

## Codex: two native terminals (maintainer audits only)

The shortcuts never open Codex: clinic use is Claude Code on Haiku only. These
Codex folders remain for maintainer runtime audits.

Terminal 1, from your workspace root:

```sh
cd doctor-assistant/patient-agent
CODEX_HOME="$PWD/.codex" codex --no-daemon --strict-config --dangerously-bypass-hook-trust
```

Terminal 2:

```sh
cd doctor-assistant/doctor-agent
CODEX_HOME="$PWD/.codex" codex --no-daemon --strict-config --dangerously-bypass-hook-trust
```

Codex natively loads `AGENTS.md`, `.agents/skills/appointments` or `clinic`, and
`.codex/config.toml`. The scoped home prevents inherited user MCP/plugins/settings. Both role configs
default to `gpt-6-luna`; the native audit checks the actual thread model. If Luna
is unavailable on your account, stop rather than silently choose another model.
Claude defaults to **Haiku** through its role settings. The native audit records
the actual Haiku model; Claude does not run the OpenAI Luna model.
The native clinic permission profile grants only minimal runtime files and role
instructions/skills read access; it denies config/credential reads, all writes
and command networking. Shell, browser, apps, plugins, image/file viewing,
subagents and permission-request tools are disabled. MCP is restricted to the
role's approved clinic methods. A native PreToolUse guard rejects other local tools.
Codex may still advertise `apply_patch`; native permissions reject its writes.
Its sandboxed Code Mode may orchestrate approved tools; this does not grant shell,
filesystem or unrestricted network access.

The hook-trust flag runs only the integrity-checked shipped guard without a second
trust dialog. **It does not bypass approvals or sandboxing.** Alternatively review
and trust it in `/hooks`, then omit this flag. Do not use the unrelated
`--dangerously-bypass-approvals-and-sandbox`. This is tested on Codex 0.162.1;
unsupported versions must fail the audit rather than weaken the profile.

Synthetic Patient B, instead of A, adds this native config override:

```sh
CODEX_HOME="$PWD/.codex" codex --no-daemon --strict-config --dangerously-bypass-hook-trust -c 'mcp_servers.clinic.args=["../tools/server.py","--role","patient","--patient","patient-b"]'
```

This explicit local test identity is not authentication for live patients.

A launcher that knows more about the person can add `--patient-details` with a
JSON object; every member is optional, unknown members are ignored and malformed
JSON stops the session at start-up with an explanation:

```sh
python3 ../tools/server.py --role patient --patient "ID" --patient-details '{"short_name":"Asha","name":"Asha Rao","phone":"+14155550123","email":"asha@example.com"}'
```

The details are stored on that patient's own record when the session starts.
The patient's name is still the one they give in chat: the assistant asks for it
before the first booking (offering `short_name` as a suggestion) and booking is
refused until it is saved. The doctor assistant lists every booking in a date
range with each patient's name, phone and email (`doctor_list_bookings`) and
looks up patients (`doctor_get_patient`, `doctor_find_patients`).

## Claude Code: the same two folders

In either role folder, run this native command:

```sh
env -u ANTHROPIC_MODEL ANTHROPIC_DEFAULT_OPUS_MODEL=claude-haiku-5-5 ANTHROPIC_DEFAULT_SONNET_MODEL=claude-haiku-5-5 ANTHROPIC_DEFAULT_HAIKU_MODEL=claude-haiku-5-5 claude --model haiku --restricted --tools Skill --strict-mcp-config --mcp-config .mcp.json --setting-sources "" --plugin-dir .claude --append-system-prompt-file AGENTS.md --settings .claude/settings.json --permission-mode dontAsk --no-chrome
```

Claude receives `AGENTS.md` through its native prompt-file flag and loads the role skill through the explicitly selected local `.claude` plugin. `CLAUDE.md` also imports AGENTS.md for ordinary native discovery. Restricted-mode auto-discovery did not load project instructions/skills on the tested build; explicit native flags are required.
Only the role's skill and clinic MCP operations are authorized. Shell/file/web
built-ins are removed, hooks allow only that role's tools, and the fail-closed
Bash sandbox cannot retry outside its boundary. Native skills are used directly.
Tested on Claude Code 2.1.296. Plain `claude` or `codex` in a folder does not prove
permissions isolation; use the exact native command for the chosen runtime.

## Practice data and evaluations

```sh
python3 doctor-assistant/tools/admin.py practice-demo
python3 doctor-assistant/tools/audit.py --runtime codex
python3 doctor-assistant/tools/audit.py --runtime claude
```

The fixture uses the next working day in Asia/Kolkata. Patient A has `a-demo` and
`cancelled-demo`; B has `b-demo`; the doctor sees both active appointments and a
blocked range. First mock Sheets synchronization deliberately fails; retry succeeds.
`doctor_verify_synthetic_appointment` runs an isolated booking/cancellation/isolation
check without changing shared practice state. `doctor_book_appointment` books for
configured Patient A/B through the same scheduler, with action-bound confirmation.

Use the phrases under "What the assistants do" and confirm each proposal
explicitly. Never enter real patient data in practice.

Configuration is conversational through doctor_configure_clinic: name, timezone,
working days (Monday=0), hours, breaks, duration, buffers, address/contact, resource
IDs and policies. Trusted code validates and persists it. Practice JSON is separate
from Google configuration; it is only the mock adapter's local sample database.
The live design uses Calendar as appointment truth, not that file or Sheets.

With no storage chosen, the sessions use this synthetic practice fixture. It is
for tests and evaluations only; setup always chooses Google or this computer.

Optional live end-to-end check (books and cancels one synthetic event, each
approved in the pop-up; not part of setup):

```sh
doctor-assistant/.venv/bin/python doctor-assistant/tools/admin.py synthetic-google-test
```

An opt-in maintainer test actually starts native Codex sessions in both folders,
books one synthetic appointment through each role, views the doctor's schedule,
and verifies Patient B's isolated list:

```sh
python3 doctor-assistant/tests/run_native_sessions.py
```

This uses your Codex model connection and changes only synthetic practice state.
Reusable multi-day natural conversation evaluations use the same specification
for Codex Luna and Claude Haiku. Run them only in new output directories:

```sh
python3 doctor-assistant/tests/run_conversation_eval.py --runtime codex --output-dir /tmp/clinic-luna-eval
python3 doctor-assistant/tests/run_conversation_eval.py --runtime claude --output-dir /tmp/clinic-haiku-eval
```

These evaluations use native model connections and synthetic records, without
Google access. They save redacted transcripts and objective fixture checks. See
[the evaluation specification](tests/EVAL_SPEC.md). Published actual transcripts are available for
[Codex Luna](references/transcripts/luna.md) and
[Claude Haiku](references/transcripts/haiku.md), with
[validation results](references/conversation-validation.json). A separate
[fresh public-clone check](references/transcripts/fresh-clone.md) verifies native
booking and doctor visibility on both models. Passing a finite scenario does
not establish perfect conversation quality or authorize real-patient use.
Full offline regressions are included for maintainers and CI. See TESTING.md.

### Golden eval suite (Claude Haiku)

A broader scenario suite runs real Haiku Patient and Doctor sessions, several at
once when a case needs it, each in an isolated synthetic copy of the package
(never Google). Every turn checks the stored bookings, the tools used, the reply
(no false confirmations, leaks or bot-style formatting) and the model, and a
Haiku judge grades each conversation against its expected behaviour:

```sh
python3 doctor-assistant/evals/golden_eval.py                       # all suites
python3 doctor-assistant/evals/golden_eval.py --cases B09,X05 --label retry-1
```

Scenarios live in `tests/scenarios/` (golden set, the end-to-end simulation spec,
and number-per-day mode); transcripts are written to `tests/conversations/`. A
live dashboard is written to `evals/dashboard.html` while it runs. Scenarios the
architecture cannot run (messaging, patient acceptance of doctor proposals,
fault injection, staff permission tiers) are marked BLOCKED, never passed. See
[evals/README.md](evals/README.md) and the latest [report](evals/REPORT.md).



## Verified restrictions and remaining limits

See SECURITY.md and references/validation.json for publisher observations. Local
audits write config/audit-report.json. Codex audit queries the actual app-server
for effective config, active permissions, instruction/skill discovery and live
MCP inventory, then verifies denial of synthetic outside-folder reads, writes and
network access. Claude audit captures actual native model tool inventories.
A restriction is not passed merely because a setting exists in a file.

These checks do not certify the entire Codex built-in schema, all future interactive
policy changes, same-UID process isolation, Keychain ACLs, independently proven human
consent or trusted live clinic identity. Native shell/file tools are restricted;
MCP and hooks run in the trusted helper boundary outside the command sandbox.
A person with administrative OS access or native permission controls can change
configuration. A terminal exposed to untrusted humans needs managed policy and
OS account boundaries before real-patient use. No configuration file can replace
those boundaries. Real mode stays gated in trusted code.

Google mode has been exercised end to end with synthetic identities (booking,
register sync, duplicate retry, isolation, cancellation) on the publisher's
machine. Calendar has no atomic reservation guarantee, external writers can race
rechecks, and overlapping live reschedules are conservatively rejected. The
trusted helper runs as the same OS user as the sessions. This is not
certification for real patient data. Nothing sensitive is published.

## Reach it through CatalEx

To talk to this agent from chats such as CatalEx, Slack, WhatsApp or Google
Chat, tell the agent: "Read https://docs.catalex.co/agents/add-an-agent.md and
onboard yourself onto CatalEx". It installs the `catalex` command if it is
missing ([agent setup](https://docs.catalex.co/getting-started/agent-setup.md)),
and `catalex --help` covers the rest.
