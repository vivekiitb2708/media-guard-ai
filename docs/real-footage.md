# Check on real footage

Nine real clips and one phone clip with planted faults. This is a small check for obvious problems, not an accuracy score.

## Real clips, unmodified

Five camera clips from [Shotstack test media](https://github.com/shotstack/test-media) (CC0) and four [CogVideoX-2B](https://github.com/zai-org/CogVideo) outputs were judged against a vertical-ad spec. Rotation, size, shape and frame rate were read correctly, after one fix described below. No quality warnings were raised. The clips were not independently labelled, so this does not prove that they are free of faults.

**Bug found:** phone clips recorded at 30 fps average 29.976 to 30.017 fps, so they failed a 30 fps rule. The rule now uses the nominal rate when the average is within 0.5% of it.

## Planted faults in one phone clip

Each version was re-encoded with H.264. Reproduce with `python benchmark/real_footage.py CLIP.mp4`.

| Planted fault | Reported |
| --- | --- |
| None | Nothing |
| Black, 3.0-4.0 s | 3.00-4.00 s |
| Freeze, 1.5 s | 4.97-6.47 s |
| Mute, 8.0-9.5 s | 8.00-9.52 s |
| Strong blur, 2-6 s | 2.00-6.00 s |
| Heavy noise, 2-6 s | 2.00-6.00 s |
| Mild blur, 2-6 s | **Missed** |
| Stutter, 0.2 s | **Missed** |
| Video cut to 300 kb/s | **Missed** |

The stutter is missed because encoding leaves held frames slightly different, and the repeat check needs identical ones. The blur and block-edge limits are set for severe cases. Set a `bitrate_kbps` rule to catch over-compressed exports. Do not rely on MediaGuard for mild softness or very short stutters.
