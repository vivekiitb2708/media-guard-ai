# Report contract · 0.1.0

A JSON object contains a version, the policy applied to the batch and an ordered files array. See [demo.json](../web/demo.json) for a complete example.

- Each row has a base file name, status, flags and events. Error rows contain only those fields. Detailed errors go to stderr.
- Video and audio metadata are null when the corresponding stream is absent. Bitrate is a container estimate in bits per second. Average frame rate is a rational string.
- Times are seconds. Event intervals begin at start and exclude end. A missing end at EOF uses container duration when available, otherwise null. A container longer than its video may overstate the final freeze.
- The start gap is audio start minus video start in milliseconds. Positive means audio starts later. Missing stream timestamps produce an unknown_start flag when both streams exist.
- A review means a flag or an event is present. Error takes precedence over review in the aggregate exit code.

## Default policy

| Check | Condition | Option |
| --- | --- | --- |
| Black | At least 98% dark pixels, 10% luma threshold, at least 0.5 s | --black-s |
| Freeze | FFmpeg freezedetect at −60 dB for at least 0.75 s | --freeze-s |
| Silence | FFmpeg silencedetect at −50 dB for at least 0.5 s | --silence-s |
| Stream timing | Absolute start difference strictly above 80 ms | --max-start-gap-ms |
| Missing audio | Video without an audio stream | Always flagged |

A freeze wholly contained in a blackout is counted once as black. Partially overlapping findings remain separate. Threshold options accept positive finite numbers.

## Operating limits

Use trusted, finite local media. Only the first video stream excluding cover art and the first audio stream are selected. The CLI permits only FFmpeg's file protocol and runs each probe and decode with a ten-minute timeout. Keep FFmpeg updated. This tool is not a sandbox for untrusted inputs. Avoid large batches of long recordings since decoder messages and the report are kept in memory.

A title card can be static, a fade can be black and a pause can be silent. Compare against the source before rejecting an export. A matching stream start does not prove synchronized content. Drift needs repeated shared markers or a separate content-based method. The parser consumes FFmpeg log messages, so rerun tests when changing FFmpeg versions.

The viewer accepts version 0.1.0 JSON up to 5 MB and 1,000 files. Treat imported verdicts as supplied data. Re-run the scanner to verify a claim. No user video is uploaded or embedded in reports.
