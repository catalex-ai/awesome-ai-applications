# Appointments, powered by CatalEx

Your WhatsApp number takes bookings for you. Works for a salon, a clinic, a tutor, a studio, or anyone
who sees people by appointment.

- **Customers message your number.** An agent answers their questions and books, moves and cancels
  their own appointments.
- **You message yourself.** Your own agent runs the day: *"who's coming tomorrow?"*, *"I'm off Friday,
  move everyone to Monday"*, *"undo that"*.
- **Can't make it?** Say *"I can't do 3 to 5 tomorrow"*. Everyone booked then moves to their next free
  time, is told in their own chat, and can pick another.
- **Customers get a reminder** the day before.
- **A website on your Mac** shows your calendar. Drag a booking to move it, click it for the details,
  or click an empty time to book someone or block it. It asks before anything changes, tells
  customers by itself, and can undo. Find highlights bookings as you type. Every setting is there too.

## Install

You need a Mac with an Apple chip, a Claude plan, and a WhatsApp number.

**With Claude Code**, which also learns your business from a description, website or price list:

> Read https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/appointments/SKILL.md
> and set it up for me.

**Or in a terminal:**

```bash
curl -fsSL https://raw.githubusercontent.com/catalex-ai/awesome-ai-applications/main/apps/appointments/install.sh | sh
```

Either way it installs what's missing, including Claude Code and [CatalEx](https://catalex.co), which
connects the agents to WhatsApp. Then it asks for your business's name and hours, connects Google
Calendar, shows a code to scan with WhatsApp, and asks for one phone number to test with. If anything
stops, run `appointments` and it continues from there.

> **Before you scan:** WhatsApp doesn't officially support linking agents like this, and it can
> restrict or ban numbers that do. Use a number you can afford to lose, not your main business line.

At first only your test number gets replies. When you're happy, add more numbers for "Appointments
(customers)" in the CatalEx app.

## Change anything

On the website (`appointments open`), by asking Claude Code, or with a command:

```
appointments settings                 every setting
appointments set duration 45          booking length
appointments set hours 10am-6pm
appointments set booking-word lesson  what you call a booking
appointments set test-number +15550100200
appointments set days-ahead "4 weeks" how far ahead people can book (2 weeks to start with)
appointments set max-upcoming 2       upcoming bookings one person can have (1 to start with)
appointments set reminder-hours 0     no reminders
appointments bookings                 the week ahead; add --find NAME to search
appointments book "Asha Rao" "2027-01-05 10:00" --phone +15550100200
appointments move ID "2027-01-06 11:00"
appointments cancel ID
appointments close "2027-01-05 15:00" "2027-01-05 17:00"
appointments undo
appointments status                   what works, and how to fix what doesn't
appointments stop                     no more customer replies, until: appointments start
appointments uninstall
```

You can also just tell your own agent: *"I'm open 10 to 6 from now on"*.

## Google Calendar

Bookings go into their own calendar, "Appointments", in your Google account. The agents see when your
main calendar is busy, so they don't book over your other plans, but not what those plans are.

Google asks for a private key, which is yours alone and free. Setup opens the right Google page: agree,
download the file, and it's picked up from Downloads (or drag it into the terminal). The key moves to
your Mac's Keychain and the file is deleted. Google may ask you to sign in again after some days;
`appointments status` shows when, and `appointments connect google` does it.

No Google? Choose to skip, and bookings are kept on your Mac.

## Good to know

- Your Mac must be on and awake for the agents to answer.
- WhatsApp only lets the agent write to people who have written to your number. If you book somebody who
  never has, your agent tells you to let them know yourself.
- Customers can move a booking until 12 hours before, book 14 days ahead, and have one upcoming
  booking at a time. Past ones don't count. If you moved them at short notice, they can still change it.
  Cancelling later than that counts as a missed booking.
  All of these are settings. None apply to you.
- It's for booking. It isn't a medical record system, and it isn't built for health rules such as HIPAA.

[Privacy](PRIVACY.md) · [Security](SECURITY.md)

## For developers

Python standard library only. Every rule is in [`appointments/desk.py`](appointments/desk.py); the
agents' tools, the website and the command all call it.

```bash
tests/run.sh                                  # no network, no accounts
python3 evals/run.py                          # real conversations on Claude Haiku; uses your Claude plan
APPOINTMENTS_SOURCE="$PWD" ./install.sh       # install this copy
APPOINTMENTS_REF=my-branch ./install.sh       # install a branch
```

The website uses [FullCalendar](https://fullcalendar.io) (MIT), [flatpickr](https://flatpickr.js.org)
(MIT), [Lucide](https://lucide.dev) icons (ISC) and the [Onest](https://github.com/simpals/onest)
typeface (OFL). They are part of the app, so the website loads nothing from the internet.
