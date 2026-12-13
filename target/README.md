# TicketBox — the third-party target

The transfer episode needs a target that is **not the app he built**. This is it:
a small support-ticket app with the same classes in a different shape, so the
viewer can check whether the method transfers or whether they only memorised
one application.

## Run it

```bash
npm run target     # http://127.0.0.1:4000
```

It binds to `127.0.0.1` only, has no dependencies, and keeps its data in memory.

## Accounts

| Email | Password | Owns |
|---|---|---|
| `sam@ticketbox.test` | `sam123` | ticket 1 |
| `ada@ticketbox.test` | `ada123` | ticket 2 |

## What it is, legally

Original code, written for this lab, in this repository. It is not a copy of a
real product, it is not a client for one, and it does not talk to any host. It is
deliberately vulnerable and it must never be exposed beyond `127.0.0.1`. The
transfer episode is a hunt on this file, not on anybody's live service.

## What is in it

Three bugs, one per class, deliberately in the shapes the series taught:

1. `GET /tickets/:id` — any logged-in user can read any ticket, internal note
   included. Object-level authorization (station 5).
2. `GET /search?q=` — the term is reflected into the page as markup. Output
   encoding (station 8).
3. `GET /login?next=` — the destination is used exactly as it arrives. Open
   redirect (station 1).

Do not read this file before the exercise if you want the black-box version.
The task is in `tasks/transfer.md`.
