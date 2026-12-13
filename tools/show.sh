#!/usr/bin/env bash
# show.sh — print the lines around a match, with the numbers they actually have.
#
#   tools/show.sh [--first|--last|--all] PATTERN [FILE] [CONTEXT]
#   tools/show.sh --selftest
#
# One frame, one highlighted line. A pattern that matches more than one line is
# refused, because picking silently would mean the take highlighted whichever
# match the file happened to have first, and in a series built on reveal order
# that is a content defect: the answer appears in the question's beat, or the
# line the shot exists to show falls out of the window. The refusal prints the
# matched lines with their content, so the operator can see which one to name
# without opening the file.
#
# The way out is to say which match, on the command line, where the frame shows
# it: --first, --last, or --all. Two matches are often the same call in two
# branches, and the beat needs one of them; a flat refusal would push the
# operator into inventing a pattern that happens to be unique instead of saying
# what it means. The flag is part of the command the viewer reads.
#
# No episode quotes a line number from a plan. A take runs this, the numbers
# come from the file at that moment, and the match is highlighted, so a reformat
# cannot make the take wrong.
#
#   PATTERN  a fixed string, not a regex. Quote it: tools/show.sh 'LIKE ?'
#   FILE     default src/features/s7.js
#   CONTEXT  rows above and below, default 2. The comparison decides: a window
#            that shows a sink needs enough context above it to include the fix.
#
# Three rules the output obeys, all of them for the viewer:
#   - the usable width is the column count minus the gutter, and the gutter is
#     as wide as the largest line number in the block plus two. A line that fits
#     the file can still fold in the window, so the width is computed, never
#     assumed;
#   - it wraps at a word boundary, never mid word. A token longer than the
#     usable width is cut at that width and the next row is marked continued;
#   - it counts its own rows first, header lines included, and narrows the
#     context until the block fits SHOW_ROWS. If it still cannot fit it fails the
#     take rather than clipping it, because a clipped screen loses rows silently.
#
# --selftest renders its fixtures through the same functions the takes use, in
# the process that is already running: no subprocess, no re-invocation through
# "$0", no reliance on the executable bit, and no dependence on how the file was
# transported. A copy that arrived over a boundary with its mode stripped off
# must still be able to prove itself, and it must prove the whole tool, not only
# the geometry: the guard's three cases and the width rule in one command.
#
# Exit 1 and a message if the pattern is not in the file, or if it is ambiguous
# and no selector was given: a take that shows an error is better than a take
# that shows nothing and looks fine.
set -euo pipefail

cols=${SHOW_COLS:-80}
budget=${SHOW_ROWS:-16}

pick=
pos=()
for a in "$@"; do
  case "$a" in
    --first|--last|--all)
      if [ -n "$pick" ] && [ "$pick" != "$a" ]; then
        echo "show: $pick and $a cannot both be given" >&2
        exit 2
      fi
      pick=$a ;;
    *) pos+=("$a") ;;
  esac
done
pat=${pos[0]:-}
file=${pos[1]:-src/features/s7.js}
ctx=${pos[2]:-2}

if [ -z "$pat" ]; then
  echo "usage: tools/show.sh [--first|--last|--all] PATTERN [FILE] [CONTEXT]" >&2
  echo "       tools/show.sh --selftest" >&2
  exit 2
fi

# --selftest reads no project file, so it is exempt from the file check. It used
# to sit after this check, which meant a copy run from a directory without src/
# answered a different question and exited before reaching its own guard.
if [ "$pat" != "--selftest" ] && [ ! -f "$file" ]; then
  echo "show: no such file: $file" >&2
  exit 1
fi

# match_hits PATTERN FILE -- sets hits to the matching line numbers, in file
# order. Returns 1 when there are none. The selftest calls this directly, so the
# guard the takes rely on is the code the selftest exercises.
match_hits() {
  local p=$1 f=$2
  mapfile -t hits < <(grep -nF -- "$p" "$f" | cut -d: -f1)
  [ "${#hits[@]}" -gt 0 ]
}

# rows <context> [quiet]  -- the whole block, one line per terminal row
rows() {
  local c=$1 quiet=${2:-}
  local n lo hi gw w
  for n in "${hits[@]}"; do
    lo=$(( n > c ? n - c : 1 ))
    hi=$(( n + c ))
    gw=$(( ${#hi} + 2 ))          # gutter: digits of the largest number, plus two
    w=$(( cols - gw ))            # usable width, computed, not assumed
    if [ -z "$quiet" ]; then
      printf '\033[2m%s:%s\033[0m\n' "$file" "$n"
    fi
    awk -v lo="$lo" -v hi="$hi" -v hit="$n" -v W="$w" -v GW="$gw" '
      function emit(nr, s, first) {
        if (first) g = sprintf("%" GW "s", nr "  ")
        else       g = sprintf("%" GW "s", "..")
        if (nr == hit) printf "\033[7m%s%s\033[0m\n", g, s
        else           printf "%s%s\n", g, s
      }
      NR >= lo && NR <= hi {
        s = $0
        ind = match(s, /[^ ]/) - 1
        if (ind < 0) ind = 0
        prefix = sprintf("%" ind "s", "")
        first = 1
        while (length(s) > W) {
          seg = substr(s, 1, W)
          p = 0
          for (i = length(seg); i > 0; i--) {
            if (substr(seg, i, 1) == " ") { p = i; break }
          }
          cut = (p > 0) ? p : W
          part = substr(s, 1, cut)
          sub(/ +$/, "", part)
          emit(NR, part, first)
          s = prefix substr(s, cut + 1)
          first = 0
        }
        emit(NR, s, first)
      }' "$file"
  done
}

# --selftest: prove this copy whole, in one command.
#
# The guard: a unique pattern must be accepted, an ambiguous one refused, a
# missing one refused. The geometry: a three digit line number is the case two
# versions of this tool disagree on, a copy that assumes a fixed 73 column width
# wraps a 74 character line at line 120 and a copy that computes 80 minus a five
# column gutter does not. Both run through the same functions the takes use.
if [ "$pat" = "--selftest" ]; then
  geo=$(mktemp)
  amb=$(mktemp)
  solo=$(mktemp)
  trap 'rm -f "$geo" "$amb" "$solo"' EXIT
  seq 1 119 | sed 's/^/x/' > "$geo"
  printf 'x%.0s' $(seq 1 74) >> "$geo"
  printf '\n' >> "$geo"
  printf 'one dup\ntwo dup\n' > "$amb"
  printf 'one solo\ntwo\n' > "$solo"

  rc=0
  if ! match_hits 'solo' "$solo" || [ "${#hits[@]}" -ne 1 ]; then rc=1; fi
  if ! match_hits 'dup' "$amb" || [ "${#hits[@]}" -ne 2 ]; then rc=1; fi
  if match_hits 'absent' "$solo"; then rc=1; fi
  if [ "$rc" -ne 0 ]; then
    echo "show.sh: WRONG COPY, the ambiguity guard failed a case" >&2
    echo "show.sh: unique, ambiguous and missing must be found, found, not found" >&2
    exit 1
  fi

  file=$geo
  hits=(120)
  code=$(rows 0 quiet | sed 's/\x1b\[[0-9;]*m//g')
  nrows=$(printf '%s\n' "$code" | wc -l)
  widest=$(printf '%s\n' "$code" | awk '{ if (length > m) m = length } END { print m+0 }')
  if [ "$nrows" -eq 1 ] && [ "$widest" -le "$cols" ]; then
    # one row on purpose: the take shows this line before the frame, and a
    # selftest that wraps costs a row the block below it needs
    echo "show.sh: ok, guard 3/3, 3-digit 1 row, widest $widest/$cols, budget $budget"
    exit 0
  fi
  echo "show.sh: WRONG COPY, three digit block drew $nrows row(s), widest $widest" >&2
  echo "show.sh: this copy is not computing its width from the gutter" >&2
  exit 1
fi

if ! match_hits "$pat" "$file"; then
  echo "show: '$pat' is not in $file" >&2
  exit 1
fi

if [ "${#hits[@]}" -gt 1 ]; then
  case "$pick" in
    --first) hits=("${hits[0]}") ;;
    --last)  hits=("${hits[-1]}") ;;
    --all)   : ;;
    *)
      printf "show: '%s' matches %s lines in %s, and a frame shows one:\n" \
        "$pat" "${#hits[@]}" "$file" >&2
      if [ "${#hits[@]}" -le 8 ]; then
        rows 0 >&2            # the same rendering a take would print, so the
                              # candidates look like the frame they will become
      else
        grep -nF -- "$pat" "$file" | sed 's/^/  /' >&2
      fi
      echo "show: say which one on the command line: --first, --last or --all" >&2
      exit 1 ;;
  esac
fi

want=$ctx
# the budget counts every row the take will draw: the header line for each hit,
# and the code rows under it.
count() { echo $(( $(rows "$1" quiet | wc -l) + ${#hits[@]} )); }
total=$(count "$ctx")
while [ "$total" -gt "$budget" ] && [ "$ctx" -gt 0 ]; do
  ctx=$((ctx - 1))
  total=$(count "$ctx")
done
if [ "$total" -gt "$budget" ]; then
  echo "show: the match needs $total rows and the budget is $budget" >&2
  echo "show: raise SHOW_ROWS or narrow the pattern" >&2
  exit 1
fi
if [ "$ctx" -lt "$want" ]; then
  printf '\033[2mshow: context narrowed from %s to %s to fit %s rows\033[0m\n' \
    "$want" "$ctx" "$budget"
fi

rows "$ctx"
