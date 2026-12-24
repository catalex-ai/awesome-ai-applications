# Privacy

**On your Mac**, in `~/.appointments/data`, readable only by your user: your settings, and customers'
names, phone numbers and bookings, including notes you add and, if you turn on `ask-reason`, what each
customer says the booking is for. At a clinic that is health information: it's off unless you turn it on. Without Google Calendar, bookings are only here.

**Google Calendar**, if you connect it: each booking's name, phone, time, title and note, in a calendar
called "Appointments" in your account. The app can see when your main calendar is busy, but by default
doesn't ask to read what's in it. If Google refuses that smaller permission, setup says so and asks for
full calendar access instead. The sign-in is kept in your Mac's Keychain.

**Claude** (Anthropic) receives the chats with your agents and the bookings they look up, under your
own Claude account's terms.

**CatalEx and WhatsApp** carry the messages. See [CatalEx's documentation](https://docs.catalex.co).

The app has no analytics and sends nothing to its authors.

`appointments uninstall` removes the agents and asks before deleting your data. The Google calendar stays
in Google until you delete it there.
