# Security

What keeps one customer from seeing or changing another's bookings is code, not instructions to an AI:

- CatalEx tells the booking tool who is writing. The agent can't choose or change it, and the
  customer's tools have no way to name another person. Without that identity, they refuse to work.
- The customer agent has nine booking tools and nothing else: no files, terminal or web. Limits, hours
  and "is it taken" are checked in code, again at the moment of saving.
- What a customer says a booking is for is shown only to them and to you. If you give that booking to
  someone else, it's removed.
- A taken time is only ever shown as not available. How often one person can look is limited.
- The owner agent answers only your own "Message yourself" chat.
- The website listens only on your Mac, needs a private key that `appointments open` passes, and
  refuses requests from other sites.

**What it doesn't protect against.** Anyone who can use your Mac account can read the data. Anyone holding
a customer's phone can act as that customer. An agent can still word something badly, so check its
conversations in the CatalEx app while you test.

Report a problem privately through this repository's Security tab.
