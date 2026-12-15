#!/bin/sh
# One detached gate run for the ep8 FIX master, on the pinned gate, with the frames
# payload supplied.
#
# The completion marker is written ONCE, at exit, and its ABSENCE is the only "not
# finished" signal. The previous version truncated the marker at launch, so the file
# existed and was empty from the first second and "the marker exists" meant nothing -
# a surface reporting a state it did not have. A stale marker from an earlier run is
# removed here, before anything starts, and nothing recreates it until this run ends.
cd /downloads/recut || exit 1
rm -f out/.gate-ep8-fix.done
printf '\n--- session started %s (pid %s) ---\n' "$(date -Is)" "$$" >> out/.gate-ep8-fix.progress

( while : ; do
    printf '%s frames=%s\n' "$(date -Is)" "$(ls out/.gate-ep8-fix/frames 2>/dev/null | wc -l)" >> out/.gate-ep8-fix.progress
    sleep 15
  done ) &
HB=$!

python3 /downloads/live-gate-1.2.32-81bcbf3f.pyz \
  --episode out/ep8-assembled-fix.mp4 \
  --timeline out/ep8.timeline.declared.json \
  --narration /downloads/ep8-narration-new-40a4f8b4.txt \
  --frames out/ep8.frames.json \
  --lab /downloads/lab \
  --terms /downloads/series-terms-bed6f3f1.json \
  --tessdata /tmp/tessdata \
  --workdir out/.gate-ep8-fix \
  --checkpoint out/.gate-ep8-fix.ckpt \
  --partial-out out/ep8-fix.sweep.partial.json \
  --json out/ep8-fix.sheet.json > out/.gate-ep8-fix.run.log 2>&1
RC=$?

kill "$HB" 2>/dev/null
printf 'exit=%s at %s frames=%s\n' "$RC" "$(date -Is)" "$(ls out/.gate-ep8-fix/frames 2>/dev/null | wc -l)" > out/.gate-ep8-fix.done
