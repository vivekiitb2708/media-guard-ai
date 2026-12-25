# Report contract · 0.3.0

A JSON object contains a version, the policy applied to the batch and an ordered files array. See [demo.json](../web/demo.json) for a complete example.

- Each row has a file name, status, flags and events. When two files in a batch share a name, parent folders are added until they differ, so check names before sharing. Error rows contain only those fields and `error`, a short reason without the local path. Detailed errors go to stderr.
- Video rows hold the stored `width` and `height`, plus optional `display_width`, `display_height` and `rotation`. Resolution limits apply to the displayed size. Pixel aspect ratio is not applied. These fields are additions to 0.3.0, so older reports stay readable.
- Video and audio metadata are null when the corresponding stream is absent. Bitrate is a container estimate in bits per second. Average frame rate is a rational string.
- Times are seconds. Event intervals begin at start and exclude end. A missing end at EOF uses container duration when available, otherwise null. A container longer than its video may overstate the final freeze.
- The start gap is audio start minus video start in milliseconds. Positive means audio starts later. Missing stream timestamps produce an unknown_start flag when both streams exist.
- A review means a flag or an event is present. Error takes precedence over review in the aggregate exit code.

## Findings and verdict

Each file also has a `findings` array and a `verdict`: `pass`, `review`, `fail` or `error`. These are additions to 0.3.0. The older `flags`, `events` and `status` fields keep their meaning, and exit codes do not change: a failed limit exits 1.

| Field | Meaning |
| --- | --- |
| rule, title, fix | Stable identifier, readable name and suggested check |
| severity | `fail` breaks a resolution or bitrate limit you set. `review` needs a person to decide. `error` means the scan did not finish |
| start, end | Seconds from the start of the file. A null start means the whole file. A null end after a start means end of file |
| measured, expected | Readable values, or null |
| approximate | Present and true when the frame rate varies, so frame times are estimates |

Blur, noise and block edges are sampled every 12th frame. A range begins at the first flagged sample and ends at the next clean or unusable one, so each edge can be up to 12 frames out. Repeated frames inside a reported freeze or blackout are listed once, under that event. The `duplicates` flag remains. For clipping, the range runs from the first to the last suspected run in a channel. At most 50 ranges per rule are listed, followed by a count of the rest.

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

The viewer accepts 0.1.0, 0.2.0 and 0.3.0 JSON up to 5 MB and 1,000 files. Treat imported verdicts as supplied data. Re-run the scanner to verify a claim. No user video is uploaded or embedded in reports.

## Audio metrics

The second FFmpeg output streams float PCM into the analyzer. Every channel has an RMS value in dBFS, a count of suspected clipping runs and a first occurrence in seconds from decoded audio start. This sample clock ignores stream offsets and timestamp gaps. Runs require at least three adjacent samples of the same sign with absolute amplitude at least 0.9999. Isolated transients do not qualify. Lossy encoding can hide clipped peaks and undistorted plateaus can trigger review.

For two channels, left_minus_right_db is the signed difference of channel RMS levels rounded to 0.001 dB. The stereo_imbalance flag applies above the absolute --imbalance-db limit (default 6) or if exactly one channel is silent. Both silent sides yield no imbalance. Silence has null RMS. A mono or multichannel program has no stereo decision.

The FFmpeg ebur128 summary supplies integrated_lufs and true_peak_dbtp. Nonfinite readings and the −70 LUFS gate floor are reported as null for unavailable loudness. The integrated value is program-wide and brief signals can be gated out. These measurements are informational. clip_risk is independent of true peak. Files without audio have null audio_metrics. Old reports can omit the field.

## Video measurements

A second decode streams native-size 8-bit grayscale frames in presentation order. Frame numbers are zero-based, with no frame rate conversion or rotation. The analyzer retains two frames plus temporary measurement arrays. Large or long clips may hit the 600 s timeout. Only fixed-size inputs up to 67,108,864 pixels per frame are supported.

Every twelfth frame starting at zero is scored on a centered, grid-aligned region up to 640 × 360. Frames below 32 pixels on either side or with crop standard deviation below 8 are skipped. Each spatial warning needs two qualifying samples anywhere in the file. The first hit is the earliest qualifying sample, which can occur after defect onset. Inadequate sampling can miss short faults or defects outside the crop. A pass is limited to evaluated checks.

| Flag | Measurement | Default |
| --- | --- | --- |
| blur | Variance of the four-neighbor Laplacian | Below --blur-floor 20 |
| noise | Median absolute mixed first difference divided by 1.34898 | Above --noise-limit 12 |
| blocking | Excess mean absolute neighbor step at 8-pixel boundaries, comparing medians against other positions and taking the weaker axis | Above --block-limit 6 |
| duplicates | Adjacent byte-identical grayscale frames with maximum luma above 25 | At least --repeat-run 3 repeats |

The noise estimate assumes independent Gaussian noise. Texture and grids can trigger false positives. Grid detection is a proxy for one kind of compression artifact. It cannot identify the codec or diagnose every artifact. Duplicates ignore chroma. They may overlap the separate FFmpeg freeze detector, which measures a near-static interval in seconds.

Optional nonnegative integer limits are --min-width, --min-height, --min-kbps and --max-kbps. Zero disables a bound. Equality passes. Dimensions are stored pixels, and kb/s is the average for the whole container including audio and overhead, using 1,000 bits per kilobit. Missing bitrate when limits apply triggers a review. Audio-only inputs skip video checks.
