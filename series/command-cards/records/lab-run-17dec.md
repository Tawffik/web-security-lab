# The run, made here, with a tree id that can be recomputed

**This run replaces the measurement that cited ef76c52 / a765ad0.** Those ids are unreachable because they were never committed: no object with either name exists in any of the 105 repositories the account can see, and GitHub will not serve a fetch by object id. Where the two references disagree, this one is real and the other is a citation of something nobody can produce.

s7 and s5b were held because their command cards name a run on tree `a765ad0` at commit `ef76c52`, and
that object exists nowhere. Checked on 17 Dec: every one of the 105 repositories the account can see was
cloned with full history, the ten plausible ones with every ref (`+refs/*`), and the largest (106,830
commits) on its own. Neither object is in any of them. GitHub will not serve a fetch by object id either,
so a dangling object is not merely unfound, it is unfetchable. A search cannot end this hold.

Running the lab can. The lab that produced these decks is on the box, it is byte-identical to the archive
it came from, and it starts.

    archive   lab-e5d0f3b.tar-6f996285.gz   sha256 0bb0749831a45070105c035e4dd328563702068e6b011501d6ccebe5b42c71ad
    checkout  /downloads/lab/lab            77 files
    digest    59f4847b9c982e1aba09da338daba6fa02569c315dcecc15342b3fd8d10e1d73
    node      v22.24.0

The digest is sha256 over the sorted `<file sha256>  <path>` list, `node_modules` and `data/probe-*`
excluded. Extracting the archive again and hashing it the same way gives the same 77-file digest, so the
tree id is not a claim about a box: anyone holding the archive gets the same number. That is the whole
difference from `a765ad0`, which nobody can recompute because nobody has the bytes.

Two captures were made from it, both against three builds started from a clean data directory:

| deck | capture | sha256 | ports | cards generated |
|---|---|---|---|---|
| s7  | `s7-capture-17dec.txt`  | `0a75fc4dbb49…` | 3811 vuln / 3812 naive / 3813 fixed | 27, 0 failed |
| s5b | `s5b-capture-17dec.txt` | `58954ca83881…` | 4401 vuln / 4402 naive / 4403 fixed | 24, 0 failed |

What the runs show, in the capture's own words:

- s7: `' OR 1=1 --` returns 3 rows on vuln and naive against 1 for an honest query, and 0 on fixed with no
  statement built. The vuln build's statement is in the capture verbatim: `WHERE name LIKE '%lamp'%'`.
- s5b: bob reads alice's order 1001 as 200 on vuln (api and page), 200 api / 404 page on naive, 404/404 on
  fixed. Bob's own order 2001 is 200 on all three builds, which is the control. Bob on `/api/admin/users`
  is 200, 200, 403.

`lab-tree-e5d0f3b.json` carries the whole record: archive, digest method, node version, per-deck capture
hashes, and the cards each capture generated. `s7-cards-17dec.json` and `s5b-cards-17dec.json` are the
generator's output from these captures, 27 and 24 cards with nothing failing.

What this does not do: it does not put these cards on a deck. The cards still have to be reconciled against
the rows they claim to be on, `check-command-cards.py` and `check-bindings.py` still have to run over the
result, and s7's eighteen removed cards stay removed until a card's run can be named row by row. The
unblock is that the run exists and can be repeated; the remaining work is the reconciliation, and it is
work, not a wait.
