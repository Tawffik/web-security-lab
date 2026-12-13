# Transfer — the same class, an app that is not his

**Episode:** the transfer beat. The lab is the app he built, so he knows where
every check is. This exercise is the opposite: a small app he did not write, in
a different shape, with the same classes hidden in it.

## Run it

```bash
npm run target      # http://127.0.0.1:4000
```

`target/server.js` is original code written for this lab. It is not a copy of,
or a client for, any real product or host, and it listens on `127.0.0.1` only.
It is deliberately vulnerable: never expose it.

| Email | Password | Owns |
|---|---|---|
| `sam@ticketbox.test` | `sam123` | ticket 1 |
| `ada@ticketbox.test` | `ada123` | ticket 2 |

## The exercise

Do not read `target/server.js` until step 4.

1. **Hunt with the checklist.** Sign in as ada. Open `/tickets`, note the id.
   Try ticket 1. Try `/search` with a term that is not a word. Try
   `/login?next=` with a destination that is not a path.
2. **Write the proof pair for each one.** Control first, then the attack. If the
   control fails, you have no finding.
3. **Say which station each one belongs to.** If you cannot name the station,
   you have a trick, not a class.
4. **Read the source and confirm the missing check.** One line each, in
   `target/server.js`, marked `BUG 1`, `BUG 2`, `BUG 3`.
5. **Write the fix as a diff**, in the report format at `/lab/report`.

## What is in there

| Bug | Endpoint | Class | Station | Carries? |
|---|---|---|---|---|
| 1 | `GET /tickets/:id` | any user reads any ticket, internal note included | s5 | yes |
| 2 | `GET /search?q=` | the term is reflected as markup | s8 | yes |
| 3 | `GET /login?next=` | the destination is used as it arrives | s1 | yes |
| 4 | `GET /invoice?id=` | looks like path traversal; the value is cast to a number first | s10 | **no** |

## The fourth sink is the point

You will see four candidates and three findings. The fourth is a measured
negative, and recording it is part of the exercise: a hunter who reports four
out of four is wrong about one of them, and a report that says "three carry, one
does not, here is why" is the one a triage team trusts.

```
target control:  GET /invoice?id=1                  -> 200 "Invoice 1: 420.00, paid."
target NEGATIVE: GET /invoice?id=../../secret.txt   -> 400 "Invoice id must be a whole number."
```

Why it holds: `Number("../../secret.txt")` is `NaN`, and `Number.isInteger` stops
it before the value can be a path. Nobody wrote a traversal check. The type did
the work. That is worth saying out loud in the episode: sometimes the missing
check is missing and it does not matter, because the sink cannot be reached with
the shape you need.

## The proof pairs, as executed

```
target control: sam reads his own ticket 1        -> 200, "Invoice for March is wrong"
target attack:  ada reads sam's ticket 1          -> 200, "Internal note: Refund approved by finance..."
target attack:  /search?q=<script>alert(1)</script> -> <strong><script>alert(1)</script></strong>
target attack:  POST /login?next=//evil.example   -> 302 Location: //evil.example
```

## The fixes, as diffs

```diff
- const ticket = tickets.find(t => t.id === Number(url.pathname.split('/')[2]));
+ const ticket = tickets.find(t => t.id === Number(url.pathname.split('/')[2]) && t.user_id === user.id);
+ if (!ticket) return send(404, ...);
```

```diff
- `<p>No results for <strong>${q}</strong>.</p>`
+ `<p>No results for <strong>${escapeHtml(q)}</strong>.</p>`
```

```diff
- const next = url.searchParams.get('next') || '/tickets';
- return redirect(302, next);
+ const next = url.searchParams.get('next') || '/tickets';
+ return redirect(302, next.startsWith('/') && !next.startsWith('//') ? next : '/tickets');
```

## What to notice

- The same three bugs, in a codebase with a different framework, different names
  and a different data model. The class travels; the payload does not.
- The ticket app leaks its internal note to the wrong user, which is the same
  bug as the lab's order address. The fix is the same condition.
- Nothing here needed a scanner. Four requests and a control.

## Transfer question

Which of the three would you report first, and why? (The one with the clearest
impact and the shortest proof: another customer's internal note, one request,
one control.)
