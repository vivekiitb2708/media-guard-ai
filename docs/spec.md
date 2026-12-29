# Delivery specs

A spec is a small YAML file holding a client's delivery rules. Start from [the example](../examples/acme-vertical.yaml) and replace every value with the client's own.

```sh
mediaguard check ./exports --spec client.yaml -o report.json
```

Everything runs locally. Nothing is uploaded.

## PDF report

```sh
mediaguard check ./exports --spec client.yaml --pdf report.pdf --client "Acme"
```

The PDF shows frames before, during and after a picture fault, or the soundtrack for a sound fault. The first 40 problems get a picture. To add pictures to a saved report, use `mediaguard-pdf report.json report.pdf --media ./exports`. Files are matched by name, and a name that matches more than one file gets no picture. The PDF contains frames from the media, so share it as carefully as the files themselves.

## Verdicts and exit codes

| Verdict | Meaning | Exit |
| --- | --- | --- |
| pass | Every rule in the spec was met and nothing needs review | 0 |
| fail | A rule was broken | 1 |
| error | A file could not be scanned, or the spec is not usable | 2 |
| review | No rule was broken, but a person should look | 3 |

With several files, error comes first, then fail, then review. A pipeline can therefore stop on 1 and 2 and let 3 through. The older `mediaguard FILES` command keeps its own exit codes.

A pass covers only the rules in the spec. Rules left out are listed as not checked. It is not a certificate from any platform or broadcaster.

## Rules

| Rule | Example | How it is measured |
| --- | --- | --- |
| container | `[mp4, mov]` | Read from the file, not its extension. MKV and WebM are told apart by extension |
| video_codec, audio_codec | `[h264]` | FFmpeg names, such as `h264`, `hevc`, `prores`, `aac`, `pcm_s16le` |
| resolution | `{min: 1080x1920}` or `[1080x1920, 1080x1080]` | Width x height as displayed, after rotation |
| aspect_ratio | `"9:16"` | Displayed shape, within 1%. Keep the quotes |
| frame_rate | `[25, 29.97]` | Nominal rate when the average is within 0.5% of it, as in most phone video. Otherwise the average. Matches within 0.005 fps, so 29.97 and 30 are different |
| duration_s | `{min: 6, max: 30}` | Container duration |
| bitrate_kbps | `{min: 5000}` | Average for the whole file, including audio. 1 kb is 1,000 bits |
| file_size_mb | `{max: 500}` | 1 MB is 1,000,000 bytes |
| audio_channels, sample_rate_hz | `[2]`, `[48000]` | First audio track |
| loudness_lufs | `{target: -14, tolerance: 1}` | Integrated loudness, EBU R128, from FFmpeg |
| true_peak_dbtp | `{max: -1}` | Highest true peak, from FFmpeg |
| filename | `"ACME_{campaign}_{version}"` | Name without its extension. Each `{word}` matches letters, digits and hyphens |

Limits are inclusive. If a file has no audio or video track and the spec has rules for one, that is a single fail. A value that cannot be read is a review.

## Review checks

`black_s`, `freeze_s` and `silence_s` take seconds or `off`. `blur`, `noise`, `blocking`, `duplicates`, `clip_risk`, `stereo_imbalance`, `start_gap` and `missing_audio` take `on` or `off`. Checks you leave out stay on with their [default settings](report.md#default-policy).

## Waivers

A waiver records an agreed exception for one file and one rule. It needs a reason and the name of the person who approved it. The finding stays in the report, marked as waived, and stops counting towards the verdict. A waiver covers every finding for that rule in that file. Waivers that match nothing are listed. A failed scan cannot be waived.

MediaGuard does not verify who approved a waiver.

## Mistakes in a spec

Unknown rule names, repeated keys, impossible ranges and incomplete waivers stop the run before any file is scanned, so a typo cannot quietly skip a check.
