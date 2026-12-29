"""Load a delivery spec and judge a scanned file against it."""
import hashlib
import math
import re
from difflib import get_close_matches
from fractions import Fraction
from pathlib import Path

import yaml

from . import findings as mf

VERSION = 1
TIMED = {"black_s": "black", "freeze_s": "freeze", "silence_s": "silence"}
SWITCHES = ("blur", "noise", "blocking", "duplicates", "clip_risk", "stereo_imbalance",
            "start_gap", "missing_audio")
AUDIO_RULES = ("audio_codec", "audio_channels", "sample_rate_hz", "loudness_lufs", "true_peak_dbtp")
VIDEO_RULES = ("video_codec", "resolution", "aspect_ratio", "frame_rate")
CONTAINERS = {"mp4", "mov", "m4a", "mkv", "webm", "avi", "mxf", "ts", "mpg", "wav", "mp3",
              "flac", "ogg", "aac", "aiff"}


class SpecError(ValueError):
    """The spec cannot be used. The message lists every problem found."""


class Loader(yaml.SafeLoader):
    """Safe YAML that refuses a repeated key instead of keeping the last one."""


def mapping(loader, node, deep=False):
    keys = [loader.construct_object(k, deep=True) for k, _ in node.value]
    for key in keys:
        if keys.count(key) > 1:
            raise SpecError(f"'{key}' appears twice (line {node.start_mark.line + 1})")
    return yaml.SafeLoader.construct_mapping(loader, node, deep)


def build_mapping(loader, node):
    data = {}
    yield data
    data.update(mapping(loader, node))


Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, build_mapping)


def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def need(ok, message):
    if not ok:
        raise SpecError(message)


def items(value):
    values = value if isinstance(value, list) else [value]
    need(values, "the list is empty")
    return values


def names(value):
    need(all(isinstance(x, str) and x for x in items(value)), "expected a name or list, such as [h264]")
    return [x.lower() for x in items(value)]


def containers(value):
    for x in names(value):
        need(x in CONTAINERS, f"unknown container '{x}'. Use one of {', '.join(sorted(CONTAINERS))}")
    return names(value)


def numbers(value):
    need(all(number(x) and x > 0 for x in items(value)), "expected a positive number or list, such as [24, 25]")
    return items(value)


def span(value, *, positive=True):
    need(isinstance(value, dict) and value and set(value) <= {"min", "max"}, "expected {min: ..., max: ...}")
    need(all(number(x) and (x > 0 or not positive) for x in value.values()),
         "min and max must be positive numbers" if positive else "min and max must be numbers")
    need("min" not in value or "max" not in value or value["min"] <= value["max"], "min is above max")
    return value


def size(text):
    match = re.fullmatch(r"([1-9]\d*)x([1-9]\d*)", str(text))
    need(match, f"'{text}' is not a size such as 1080x1920")
    return [int(match[1]), int(match[2])]


def resolution(value):
    if not isinstance(value, dict):
        return {"any": [size(x) for x in items(value)]}
    need(value and set(value) <= {"min", "max"}, "expected {min: 1080x1920} or a list of sizes")
    out = {k: size(v) for k, v in value.items()}
    need(len(out) < 2 or all(a <= b for a, b in zip(out["min"], out["max"])), "min is above max")
    return out


def ratios(value):
    for x in items(value):
        need(isinstance(x, str) and re.fullmatch(r"[1-9]\d*(\.\d+)?:[1-9]\d*(\.\d+)?", x),
             'write the ratio in quotes, such as "9:16"')
    return items(value)


def loudness(value):
    need(isinstance(value, dict) and set(value) == {"target", "tolerance"} and all(map(number, value.values())),
         "expected {target: -14, tolerance: 1}")
    need(-70 < value["target"] < 0 <= value["tolerance"], "target must be between -70 and 0, tolerance 0 or more")
    return value


def template(value):
    need(isinstance(value, str) and value, "expected text such as \"ACME_{campaign}_{version}\"")
    need(re.fullmatch(r"(?:[^{}/\\]|\{\w+\})+", value), "use {word} for the parts that change, without folders")
    return value


RULES = {"container": containers, "video_codec": names, "audio_codec": names, "resolution": resolution,
         "aspect_ratio": ratios, "frame_rate": numbers, "duration_s": span, "bitrate_kbps": span,
         "file_size_mb": span, "audio_channels": numbers, "sample_rate_hz": numbers,
         "loudness_lufs": loudness, "true_peak_dbtp": lambda v: span(v, positive=False), "filename": template}


def section(data, key, allowed, problems):
    """Return a mapping, reporting unknown keys so a typo cannot skip a check."""
    value = data.get(key)
    if value is None:
        return {}
    if not isinstance(value, dict):
        problems.append(f"{key}: expected a list of 'name: value' lines")
        return {}
    for name in value:
        if name not in allowed:
            close = get_close_matches(str(name), allowed, 1)
            problems.append(f"{key}.{name}: unknown name" + (f". Did you mean '{close[0]}'?" if close else ""))
    return {k: v for k, v in value.items() if k in allowed}


def parse(text):
    """Validate the text of a spec. Raises SpecError listing every problem."""
    try:
        data = yaml.load(text, Loader)  # Loader extends SafeLoader.
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        raise SpecError("Not valid YAML" + (f" near line {mark.line + 1}" if mark else "")) from exc
    need(isinstance(data, dict), "Expected a spec that starts with 'mediaguard_spec: 1'")
    problems = []
    for key in data:
        if key not in ("mediaguard_spec", "name", "rules", "review", "waivers"):
            close = get_close_matches(str(key), ("name", "rules", "review", "waivers"), 1)
            problems.append(f"{key}: unknown section" + (f". Did you mean '{close[0]}'?" if close else ""))
    if data.get("mediaguard_spec") is not VERSION and data.get("mediaguard_spec") != VERSION:
        problems.append(f"mediaguard_spec: expected {VERSION}")
    if not isinstance(data.get("name"), str) or not data["name"].strip():
        problems.append("name: give the spec a name")
    rules = {}
    for key, value in section(data, "rules", RULES, problems).items():
        try:
            rules[key] = RULES[key](value)
        except SpecError as exc:
            problems.append(f"rules.{key}: {exc}")
    if not rules and not problems:
        problems.append("rules: add at least one rule")
    policy, off = {}, []
    for key, value in section(data, "review", (*TIMED, *SWITCHES), problems).items():
        if value is False or value == "off":
            off.append(TIMED.get(key, key))
        elif key in TIMED and number(value) and value > 0:
            policy[key] = value
        elif key in TIMED:
            problems.append(f"review.{key}: expected seconds or off")
        elif value is not True and value != "on":
            problems.append(f"review.{key}: expected on or off")
    waivers = data.get("waivers") or []
    fields = ("file", "rule", "reason", "approved_by")
    if not isinstance(waivers, list):
        problems.append("waivers: expected a list")
        waivers = []
    known = {*RULES, *TIMED.values(), *SWITCHES, "unknown_start"}
    for i, w in enumerate(waivers, 1):
        if not isinstance(w, dict) or set(w) != set(fields) or not all(
                isinstance(x, str) and x.strip() for x in w.values()):
            problems.append(f"waivers, item {i}: give {', '.join(fields)} as text")
        elif w["rule"] not in known:
            problems.append(f"waivers, item {i}: unknown rule '{w['rule']}'")
    if problems:
        raise SpecError("\n".join(problems))
    return {"name": data["name"].strip(), "rules": rules, "policy": policy, "off": off, "waivers": waivers,
            "sha256": hashlib.sha256(text.encode()).hexdigest()}


def load(path):
    try:
        return parse(Path(path).read_text(encoding="utf-8-sig"))
    except UnicodeDecodeError as exc:
        raise SpecError("The spec is not a UTF-8 text file") from exc


def between(limits, unit):
    if len(limits) == 2:
        return f"{limits['min']:g} to {limits['max']:g} {unit}"
    return f"at least {limits['min']:g} {unit}" if "min" in limits else f"at most {limits['max']:g} {unit}"


def inside(x, limits):
    return limits.get("min", -math.inf) - 1e-9 <= x <= limits.get("max", math.inf) + 1e-9


def one_of(values):
    words = [f"{x:g}" if number(x) else str(x) for x in values]
    return " or ".join(filter(None, [", ".join(words[:-1]), words[-1]]))


def ratio(text):
    a, b = text.split(":")
    return Fraction(a) / Fraction(b)


def measure(rule, want, row, stem):
    """Return (passed, measured, expected). passed is None if it could not be measured."""
    video, audio, sound = row["video"] or {}, row["audio"] or {}, row["audio_metrics"] or {}
    if rule == "container":
        return row["container"] in want, row["container"], one_of(want)
    if rule == "video_codec":
        return video["codec_name"] in want, video["codec_name"], one_of(want)
    if rule == "audio_codec":
        return audio["codec_name"] in want, audio["codec_name"], one_of(want)
    if rule == "resolution":
        have = [video["display_width"], video["display_height"]]
        def show(x):
            return f"{x[0]}x{x[1]}"
        if "any" in want:
            return have in want["any"], show(have), one_of(map(show, want["any"]))
        ok = all(have[i] >= want.get("min", have)[i] and have[i] <= want.get("max", have)[i] for i in (0, 1))
        words = " and ".join(f"{word} {show(want[k])}" for k, word in (("min", "at least"), ("max", "at most")) if k in want)
        return ok, show(have), words
    if rule == "aspect_ratio":
        have = video["display_aspect"]
        ok = any(abs(have / float(ratio(x)) - 1) <= .01 for x in want)
        return ok, f"{video['display_width']}x{video['display_height']} ({have:.3f}:1)", one_of(want)
    if rule == "frame_rate":
        average, nominal = mf.rate(video["avg_frame_rate"]), mf.rate(video.get("nominal_frame_rate"))
        have = average or nominal
        if have is None:
            return None, None, one_of(want) + " fps"
        # Phones drift slightly around the rate they record at. Judge the rate they aim for.
        if average and nominal and abs(average / nominal - 1) <= .005:
            have = nominal
        varies = " average, variable" if average and nominal and have != nominal else ""
        shown = f"{have:.3f}".rstrip("0").rstrip(".")
        return any(abs(have - x) <= .005 for x in want), f"{shown} fps{varies}", one_of(want) + " fps"
    if rule == "audio_channels":
        return audio["channels"] in want, str(audio["channels"]), one_of(want)
    if rule == "sample_rate_hz":
        return int(audio["sample_rate"]) in want, f"{audio['sample_rate']} Hz", one_of(want) + " Hz"
    if rule == "loudness_lufs":
        have, low, high = sound["integrated_lufs"], want["target"] - want["tolerance"], want["target"] + want["tolerance"]
        text = "too quiet to measure" if have is None else f"{have:g} LUFS"
        return have is not None and inside(have, {"min": low, "max": high}), text, f"{low:g} to {high:g} LUFS"
    if rule == "true_peak_dbtp":
        have = sound["true_peak_dbtp"]
        if have is None:  # Digital silence has no peak, so only a minimum can fail.
            return "min" not in want, "no signal", between(want, "dBTP")
        return inside(have, want), f"{have:g} dBTP", between(want, "dBTP")
    if rule == "filename":
        parts = re.split(r"(\{\w+\})", want)
        pattern = "".join(r"(?:[^\W_]|-)+" if x.startswith("{") else re.escape(x) for x in parts)
        return re.fullmatch(pattern, stem) is not None, stem, want
    values = {"duration_s": (row["duration"], 1, "s"), "bitrate_kbps": (row["bit_rate"], 1000, "kb/s"),
              "file_size_mb": (row["size_bytes"], 1_000_000, "MB")}
    raw, scale, unit = values[rule]
    try:
        have = float(raw) / scale
    except (TypeError, ValueError):
        return None, None, between(want, unit)
    digits = 0 if unit == "kb/s" else 2
    return inside(have, want), f"{have:.{digits}f} {unit}", between(want, unit)


def judge(row, spec):
    """Add rule results to a scanned row, drop checks turned off and apply waivers."""
    found = [x for x in row["findings"] if x["rule"] not in spec["off"]]
    row["flags"] = [x for x in row["flags"] if x not in spec["off"]]
    row["events"] = [x for x in row["events"] if x["kind"] not in spec["off"]]
    if row["status"] != "error":
        rules = spec["rules"]
        needs = {"audio": [r for r in rules if r in AUDIO_RULES], "video": [r for r in rules if r in VIDEO_RULES]}
        absent = [kind for kind in needs if needs[kind] and not row[kind]]
        for kind in absent:
            found = [x for x in found if x["rule"] != f"missing_{kind}"]
            found.append(mf.finding(f"missing_{kind}", measured="0 tracks found",
                                    expected=f"{kind} that meets " + ", ".join(needs[kind]), severity="fail"))
        for rule, want in rules.items():
            if any(rule in needs[kind] for kind in absent):
                continue
            passed, have, expected = measure(rule, want, row, Path(row["name"]).stem)
            if passed is None:
                found.append(mf.finding(rule, measured="could not be measured", expected=expected, severity="review"))
            elif not passed:
                found.append(mf.finding(rule, measured=have, expected=expected))
        for x in found:
            for w in spec["waivers"]:
                name = row["name"] if "/" in w["file"] else row["name"].rsplit("/", 1)[-1]
                if w["file"] == name and w["rule"] == x["rule"]:
                    x["waived"] = {"reason": w["reason"], "approved_by": w["approved_by"]}
    row["findings"] = mf.ordered(found)
    row["verdict"] = mf.verdict(found)
    if row["status"] != "error":
        row["status"] = "pass" if row["verdict"] == "pass" else "review"
    return row


def describe(spec, rows):
    """Record what was and was not checked, so a pass is never overstated."""
    used = [(row["name"].rsplit("/", 1)[-1], row["name"], x["rule"])
            for row in rows for x in row["findings"] if "waived" in x]
    unused = [w for w in spec["waivers"] if not any(w["file"] in u[:2] and w["rule"] == u[2] for u in used)]
    return {"name": spec["name"], "schema": VERSION, "sha256": spec["sha256"], "checked": list(spec["rules"]),
            "rules": spec["rules"],
            "not_checked": [r for r in RULES if r not in spec["rules"]], "off": spec["off"],
            "unused_waivers": [{"file": w["file"], "rule": w["rule"]} for w in unused]}
