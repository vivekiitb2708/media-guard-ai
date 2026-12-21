# Quick scan in your browser

Open [MediaGuard](https://vivekiitb2708.github.io/media-guard-ai/?v=050). Choose **Scan sample** for a fresh scan of the included ribbon video. The initial seven-file demo contains saved Python results. **Load demo** restores those examples.

1. Drag a batch into the green panel or use **Choose files**. Start with a short MP4 or WAV supported by your browser.
2. Keep the tab open. Progress shows the current file and percentage of the batch. Cancel discards the new batch and preserves the previous report. A running browser audio decode may need to finish first.
3. Select **Review** or **Error**. Select a time range to seek to that point in the local preview. Unmute to check audio. Confirm intended transitions and pauses against the original edit.
4. **Save PDF** exports a compact summary of the entire batch, regardless of the active filter. **Save JSON** preserves precise values and original file names. The PDF shortens long names and replaces unsupported characters. Check names before sharing.
5. **Open JSON** reloads the measurements. The source media is absent from exports. Choose the media again to rescan it.

## What runs where

The browser decodes selected files through local object URLs. The app makes no request to upload a selected file. It loads its own interface and sample assets from the site. Starting a new report, returning to the demo or closing the tab releases the old previews. Avoid sharing the exported report if file names are confidential.

| Property | Browser quick scan | Python scan |
| --- | --- | --- |
| Setup | Browser with local media decoding | Python, NumPy, FFmpeg and ffprobe |
| Batch size | Up to 10 files, each up to 100 MB and 300 seconds | Local compute and per-process timeout |
| Video | Black and near-static intervals sampled every 250 ms | FFmpeg intervals, full grayscale repeats, sampled spatial checks |
| Audio | Up to 50 MB and 120 seconds, subject to codec support | Integrated loudness, true peak, stream timing and channel checks |
| Output | Browser JSON 0.5.0, PDF summary | Scanner JSON 0.3.0, optional editor PDF |

### Reproduce a threshold change

Run **Scan sample** with defaults. The one-second blackout appears at 2–3 s. Set **Black frames** to 1.25 s, enter optional studio and project labels, then scan the sample again. The blackout now falls below the minimum. Check the PDF and JSON before sharing. Reset settings restores defaults for future scans. Each scan keeps its original settings. Opening JSON restores the report without changing the next scan settings. Browser 0.4.0 reports remain readable.

The three duration controls accept 0.25–10 seconds in 0.25-second increments. Raising them can hide genuine faults. For client work, record the agreed thresholds and confirm flagged moments manually. The [pricing page](https://vivekiitb2708.github.io/media-guard-ai/pricing.html) opens an email draft with no attachments. Quotes and payment are handled separately.

### Default review rules

The video element seeks to 4 sample positions per second. Frames are drawn at 160 × 90. A sample is black when at least 98% of luminance values are at most 25/255. Black intervals need 0.5 seconds. A freeze needs 0.75 seconds between near-identical nonblack samples with mean absolute brightness difference at most 0.6. Static title cards can trigger warnings. Fast cuts and very short glitches may be missed. Browser seeking can shift boundaries.

Audio is decoded to 48 kHz. All channels must stay below approximately −50 dBFS in 10 ms windows for at least 0.5 seconds to flag silence. Three adjacent same-sign near-full-scale samples trigger a clipping warning. Stereo imbalance requires more than 6 dB RMS difference or one silent side. Resampling can affect peaks. Audio times start at decoded audio zero. A duration mismatch over 250 ms prompts review. Some video containers prevent audio decoding. A review flag identifies skipped checks. A pass only applies to the checks performed.

### Repeatable browser verification

With Google Chrome installed, run these commands from the repository root. The test server binds to loopback on a temporary port. No customer media is used.

```sh
node --test tests/quick.test.js
python -m pip install playwright
python tests/browser_scan.py
```
