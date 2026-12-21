# Evaluation protocol

Use these tasks to test a proposed media pipeline. Give the candidate the inputs and configuration. Keep expected outcomes separate until outputs are captured. Run in a clean checkout with Python and FFmpeg versions recorded.

Generate inputs with `python samples.py` and `python video_fixture.py`. Run the candidate first, then use `python mediaguard.py FILE` as a reference. Review the command, JSON, exit status and an explanation for every mismatch.

| Input | Required outcome under default policy |
| --- | --- |
| samples/visual-check.mkv | First spatial hits at frames 24, 48 and 72, first repeated frame 97 and 23 repeats total |
| samples/stereo-check.wav | One suspected left-channel clip at 1 s and a +12.05 dB channel difference within 0.05 dB |
| samples/control.mkv | Pass without alerts |
| samples/dropouts.mkv | Black from 1–2 s and silence near 3–4.5 s. Avoid double-counting the blackout as frozen video |
| samples/hold.mkv | Freeze beginning near 4 s through EOF |
| samples/muted.mkv | Missing audio flag, distinct from silence |
| web/ribbon.mp4 | Three events matching the bundled report within 80 ms |

## Additional challenges

1. Raise all three duration thresholds to two seconds on the dropout clip. Require a pass. Verify that the original timestamps are unchanged when the default policy is restored.
2. Delay the audio stream by 200 ms as in the integration test. Require a positive 200 ms start gap and review. Explain why this does not guarantee an audible defect.
3. Place an invalid media file before a valid control. Require an error for the first file and a pass for the second. The process must exit 2.
4. Change the source frame rate and the start of the held frame. Compare against the known injection time within one frame plus the timestamp rounding error. This checks for hard-coded answers.

## Record a result

For every case record the input generator, versions, threshold policy, expected and actual intervals, signed start error, status and exit code. Mark a case correct only when the event kinds, interval tolerances, status and exit code agree. Separately grade whether the explanation mentions a plausible false positive. Report individual failures alongside any aggregate count. These fixtures do not estimate performance on real customer footage.

## Visual calibration

At 12 fps, five two-second stages use the same geometric target. The first stage is a control. The next three introduce spatial smoothing, seeded Gaussian noise and synthetic 8 × 8 brightness offsets. The last stage holds a single frame. The spatial faults are injected directly before lossless encoding. This demonstrates detection of grid patterns and does not measure codec accuracy.

To check the delivery rules independently, scan the clean control with `--min-width 480 --min-height 270`, then change the minimum height to 271. Only the second run should flag resolution. Use the integer bitrate boundary fixtures in tests/test_video.py.
