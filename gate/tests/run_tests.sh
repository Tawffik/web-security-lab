#!/usr/bin/env bash
# End-to-end tests for the episode gate.
#
# Two episodes are cut from the same fixtures the real ones are made of: TRACE
# cards at 1920x1080, live terminal and browser frames, real speech on the
# audio track. One must pass, one must fail every check with the right reason.
set -uo pipefail
cd "$(dirname "$0")/.."
TESSDATA="${TESSDATA:-/downloads/tessdata}"
FIX=tests/fixtures
JFK="${JFK:-/downloads/jfk.wav}"
fails=0
# The whole suite takes about two minutes. On a box with a short command
# timeout, GATE_SUITE_PART=1 and GATE_SUITE_PART=2 run it in two halves.
PART="${GATE_SUITE_PART:-all}"
want() { [ "$PART" = all ] || [ "$PART" = "$1" ]; }

say() { printf '\n== %s\n' "$*"; }
ok()  { printf '   PASS  %s\n' "$*"; }
bad() { printf '   FAIL  %s\n' "$*"; fails=$((fails+1)); }

expect() {  # expect <file> <needle> <label>
  if grep -qF -- "$2" "$1"; then ok "$3"; else bad "$3 (missing: $2)"; fi
}
expect_re() {  # expect_re <file> <regex> <label>
  if grep -qE -- "$2" "$1"; then ok "$3"; else bad "$3 (no match: $2)"; fi
}

say "bootstrap (clean checkout)"
python3 - <<'PYBOOT' || exit 1
import importlib.util, subprocess, sys
missing = [m for m in ("arabic_reshaper", "bidi") if not importlib.util.find_spec(m)]
if missing:
    print("   installing", missing, "(fixtures only)")
    subprocess.run([sys.executable, "-m", "pip", "install", "--user", "--quiet",
                    "arabic-reshaper", "python-bidi"], check=True)
PYBOOT
if [ ! -f "$JFK" ]; then
  echo "   fetching the speech sample to $JFK"
  curl -sL --max-time 90 -o "$JFK" \
    https://github.com/ggerganov/whisper.cpp/raw/master/samples/jfk.wav || bad "jfk.wav download"
fi
[ -f "$JFK" ] && ok "speech sample present" || bad "speech sample missing"

say "real frames from the series"
python3 tests/check_real_frames.py || bad "real frames"

say "unit tests"
python3 tests/test_units.py -q 2>&1 | tail -3
python3 tests/test_units.py -q >/dev/null 2>&1 || bad "unit tests"

say "ffmpeg 4.4 fallback path"
python3 - <<'PYCFR' && ok "cfr flag falls back to -vsync and encodes" || bad "cfr fallback"
import os, subprocess, sys
sys.path.insert(0, "tests")
os.environ["FFMPEG_FPS_MODE"] = "legacy"
import importlib
import make_fixture
importlib.reload(make_fixture)
flag = make_fixture.cfr_flag()
assert flag == ["-vsync", "cfr"], flag
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                "color=c=black:s=320x180:d=1"] + flag + ["-r", "30", "/tmp/cfr-test.mp4"],
               check=True, capture_output=True)
PYCFR

say "a held frame is measured on the picture, not on the label"
python3 - <<'PYHELD' && ok "a moving screen is not a hold; a frozen one is" || bad "held-frame measurement"
import subprocess, sys, tempfile, os
sys.path.insert(0, ".")
from PIL import Image, ImageDraw
import probe

src = Image.open("tests/real/ep02-live-terminal.png").convert("RGB")
w, h = src.size
tmp = tempfile.mkdtemp(prefix="held-")

def build(name, frames):
    paths = []
    for i, im in enumerate(frames):
        p = os.path.join(tmp, f"{name}{i:02d}.png")
        im.save(p)
        paths.append(p)
    out = os.path.join(tmp, f"{name}.mp4")
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", "1/2",
                    "-i", os.path.join(tmp, f"{name}%02d.png"),
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "5", out],
                   check=True, capture_output=True)
    return out

def sample(video, duration):
    times = [0.5 + 2 * i for i in range(int(duration // 2))]
    sigs, samples = [], []
    for i, t in enumerate(times):
        p = os.path.join(tmp, f"{os.path.basename(video)}-{i}.png")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", video,
                        "-frames:v", "1", p], check=True, capture_output=True)
        sigs.append(probe.frame_signature(p))
        samples.append(probe.FrameSample(t=t, path=p, label="live", signals={}))
    changes = [float("nan")] + [probe.picture_change(sigs[i - 1], sigs[i])
                                for i in range(1, len(sigs))]
    return probe.held_spans(samples, changes, duration), changes

# the same live frame six times: one frozen picture
still = build("still", [src] * 6)
spans, changes = sample(still, 12.0)
assert len(spans) == 1, [s["seconds"] for s in spans]
assert spans[0]["seconds"] >= 11.0, spans

# the same live frame with a typed word added every 2 s: a screen that moves
typed = []
for i in range(6):
    im = src.copy()
    # The change has to be bigger than the measure's own threshold or the test is asking a
    # 0.3 per cent detector to see a 0.04 per cent mark. A 66x8 px bar is six cells of a
    # 160x90 grid; this one is about 0.6 per cent of the frame.
    ImageDraw.Draw(im).rectangle([60, 200 + 40 * i, 60 + 300, 240 + 40 * i], fill=(230, 230, 230))
    typed.append(im)
moving = build("moving", typed)
spans, changes = sample(moving, 12.0)
assert len(spans) >= 5, [s["seconds"] for s in spans]
assert max(s["seconds"] for s in spans) <= 3.0, [s["seconds"] for s in spans]
print(f"   still: {len(spans)} span(s) ... moving: {len(spans)} span(s), "
      f"longest {max(s['seconds'] for s in spans):.1f} s")
PYHELD

say "fixtures"
if [ ! -f "$FIX/episodes/ep-good.mp4" ]; then
  python3 tests/make_fixture.py "$JFK" || { bad "fixture build"; exit 1; }
fi
ok "fixtures present"

say "ep-good must pass and exit 0"
python3 gate.py --episode "$FIX/episodes/ep-good.mp4" \
  --timeline "$FIX/episodes/ep-good.timeline.json" \
  --narration "$FIX/episodes/ep-good.narration.json" \
  --lab "$FIX/lab" --tessdata "$TESSDATA" --language en \
  --json /tmp/gate-good.json > /tmp/gate-good.txt 2>&1
code=$?
[ $code -eq 0 ] && ok "exit code 0" || bad "exit code $code (expected 0)"
expect /tmp/gate-good.txt "VERDICT       PASS" "verdict PASS"
expect /tmp/gate-good.txt "LIVE RATIO    PASS    60.0% live, 100.0% content (18.0 s live, 12.0 s card" "live 60% measured in seconds"
expect /tmp/gate-good.txt "NARRATION SYNC PASS" "sync within 40 ms at start, middle and end"
expect /tmp/gate-good.txt "LINE NUMBERS  PASS    6 numbered code rows" "gutter numbers checked against the lab"

say "ep-bad must fail every check, for the right reason, and exit non-zero"
python3 gate.py --episode "$FIX/episodes/ep-bad.mp4" \
  --timeline "$FIX/episodes/ep-bad.timeline.json" \
  --narration "$FIX/episodes/ep-bad.narration.json" \
  --lab "$FIX/lab" --tessdata "$TESSDATA" --language en \
  --json /tmp/gate-bad.json > /tmp/gate-bad.txt 2>&1
code=$?
[ $code -ne 0 ] && ok "exit code $code" || bad "exit code 0 (expected non-zero)"
expect /tmp/gate-bad.txt "DURATION      FAIL" "duration fails"
expect /tmp/gate-bad.txt "difference +0.533 s" "duration reports the real difference"
expect /tmp/gate-bad.txt "under the 45% floor" "100% cards fails the live floor"
expect /tmp/gate-bad.txt "offset over tolerance: line b-l02 starts +120 ms" "120 ms offset caught"
expect /tmp/gate-bad.txt "voiced in the wrong place: line b-l03" "unvoiced line caught"
expect /tmp/gate-bad.txt 'card says line 52 = "const total = item.price_cents * quantity;"' "wrong gutter number caught"
expect /tmp/gate-bad.txt "that text is at src/features/s2.js:81" "the real line number is reported"
expect /tmp/gate-bad.txt '"undefined" on a card at 8.5 s' "placeholder caught"
expect /tmp/gate-bad.txt "empty frame at 14.5 s" "a blank frame is a defect, not an ambiguity"
expect /tmp/gate-bad.txt "content share 90.2%: live plus card is 18.5 s of 20.5 s; empty is 2.0 s (9.7%)" "content share reported beside the live share"
expect /tmp/gate-bad.txt "LONGEST FRAME FAIL    longest unchanged picture 7.0 s from 0:00.00, over the 3.5 s limit" "the longest held frame is measured on the picture, with where it starts"
expect /tmp/gate-bad.txt "a frame is held while less than 0.3% of the picture changes" "the hold threshold is stated in the report, at the 3.5 s bar the standard sets"
expect /tmp/gate-bad.txt "0:07.00  live hold, 6.0 s" "two different pictures are two holds, not one long hold"
expect /tmp/gate-bad.txt "PROVES  the file's duration matches the planned timeline within 0.06 s" "each check says what it proves"
expect /tmp/gate-bad.txt "CANNOT  whether a live frame is legible, whether a result on screen has a control" "the live ratio names legibility and the missing control"
expect /tmp/gate-bad.txt "CANNOT  whether a claim on screen matches what the frame shows" "the card checks name the claim-versus-frame gap"
expect /tmp/gate-bad.txt "CANNOT  whether the cut is any good, whether a beat is missing from it, or whether the episode teaches anything" "duration does not claim to judge the episode"
expect /tmp/gate-bad.txt "VERDICT       FAIL" "verdict FAIL"

say "one frame held past the limit fails the cut"
python3 - <<'PYHOLDCLIP'
import os, subprocess
from PIL import Image
tmp = "/tmp/gate-holdclip"
os.makedirs(tmp, exist_ok=True)
src = Image.open("tests/real/ep00-card-limits.png").convert("RGB")
for i in range(10):
    src.save(os.path.join(tmp, f"f{i:02d}.png"))
subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", "1/2",
                "-i", os.path.join(tmp, "f%02d.png"), "-c:v", "libx264",
                "-pix_fmt", "yuv420p", "-r", "5", os.path.join(tmp, "hold.mp4")],
               check=True, capture_output=True)
PYHOLDCLIP
python3 gate.py --episode /tmp/gate-holdclip/hold.mp4 --lab "$FIX/lab" \
  --tessdata "$TESSDATA" --language en > /tmp/gate-holdclip.txt 2>&1
code=$?
[ $code -ne 0 ] && ok "exit code $code" || bad "exit 0 with a 20 s held card"
expect /tmp/gate-holdclip.txt "longest frame runs 20.0 s from 0.0 s, over the 3.5 s limit" "a 20 s hold fails the 3.5 s ceiling"
expect /tmp/gate-holdclip.txt "0:00.00  live hold, 20.0 s (biggest change inside it 0.000%) - a live hold has to be re-shot or covered" "the note names the kind and the fix"

if want 2; then
say "an episode with no timeline says which checks were skipped and cannot pass"
python3 gate.py --episode "$FIX/episodes/ep-good.mp4" \
  --lab "$FIX/lab" --tessdata "$TESSDATA" --language en > /tmp/gate-notimeline.txt 2>&1
code=$?
[ $code -eq 2 ] && ok "exit code 2" || bad "exit code $code (expected 2 for INCOMPLETE)"
expect /tmp/gate-notimeline.txt "DURATION      SKIPPED no timeline supplied, frame checks only, duration and narration sync not run" "duration says it was not run"
expect /tmp/gate-notimeline.txt "NARRATION SYNC SKIPPED no timeline supplied" "narration sync says it was not run"
expect /tmp/gate-notimeline.txt "LIVE RATIO    PASS" "the frame checks still ran"
expect /tmp/gate-notimeline.txt "VERDICT       INCOMPLETE  (not run: DURATION, NARRATION SYNC)" "the verdict names the checks that did not run"

say "the line-number check refuses to pass a code card it cannot verify"
mkdir -p /tmp/empty-lab
python3 gate.py --episode "$FIX/episodes/ep-good.mp4" \
  --timeline "$FIX/episodes/ep-good.timeline.json" \
  --narration "$FIX/episodes/ep-good.narration.json" \
  --lab /tmp/empty-lab --tessdata "$TESSDATA" --language en > /tmp/gate-nolab.txt 2>&1
code=$?
[ $code -ne 0 ] && ok "exit code $code" || bad "exit 0 with no lab checkout"
expect /tmp/gate-nolab.txt "LINE NUMBERS  FAIL" "a code card with no resolvable source fails"

say "a directory of episodes gives one table"
python3 gate.py --dir "$FIX/episodes" --lab "$FIX/lab" --tessdata "$TESSDATA" \
  --language en --json /tmp/gate-dir.json > /tmp/gate-dir.txt 2>&1
expect /tmp/gate-dir.txt "episode                     duration  live%" "table header"
expect_re /tmp/gate-dir.txt "^ep-good +30\.0 +60\.0 +100\.0 +6\.5 +ok +ok +ok +[0-9]+ +PASS$" "good row"
expect_re /tmp/gate-dir.txt "^ep-bad +20\.5 +0\.0 +9[0-9]\.[0-9] +8\.5 +FAIL +FAIL +FAIL +[0-9]+ +FAIL$" "bad row"
expect /tmp/gate-dir.txt "What this table establishes: for each episode, its duration against its plan" "the table footer says what it establishes"
expect /tmp/gate-dir.txt "What it does not establish: whether a frame is legible, whether a result on screen has a control, whether a claim on screen matches what the frame shows" "the table footer names the three properties that bit us"

fi

printf '\n'
if [ $fails -eq 0 ]; then
  echo "all gate tests passed"
  exit 0
fi
echo "$fails check(s) failed"
exit 1
