"""Read one local video and report measurements for its first video/audio tracks."""

import json
import os
import re
import subprocess
import sys
from fractions import Fraction
from pathlib import Path


def run(*args):
    # Ignore FFREPORT so that this check never writes a diagnostic log.
    env = {k: v for k, v in os.environ.items() if k != "FFREPORT"}
    proc = subprocess.run(args, capture_output=True, text=True, errors="replace", env=env)
    if proc.returncode:
        raise RuntimeError(f"{args[0]} exited with status {proc.returncode}")
    return proc


def number(value):
    try:
        return round(float(Fraction(value)), 6)
    except (TypeError, ValueError, ZeroDivisionError, OverflowError):
        return None


def measure_audio(log):
    integrated = re.findall(r"\bI:\s*(\S+) LUFS", log)
    peaks = re.findall(r"True peak:\s*Peak:\s*(\S+) dBFS", log)
    peak = number(peaks[-1]) if peaks else None
    # A digital silence can report a -70 LUFS gate floor and a -inf peak.
    silent = bool(peaks and peaks[-1] == "-inf")
    return {
        "integrated_lufs": number(integrated[-1]) if integrated and not silent else None,
        "true_peak_dbtp": peak,
        "nonzero_signal_detected": False if silent else (True if peak is not None else None),
    }


def inspect(path, report):
    if not path.is_file():
        raise ValueError("Expected a local video file")
    source = ["-protocol_whitelist", "file", "-i", str(path.resolve())]
    fields = ("format=duration:stream=index,codec_type,width,height,avg_frame_rate,duration"
              ":stream_disposition=attached_pic")
    probe = run("ffprobe", "-v", "error", "-show_entries", fields, "-of", "json", *source)
    info = json.loads(probe.stdout)
    streams = info.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not video:
        raise ValueError("No video stream")
    report.update(
        duration_s=number(info.get("format", {}).get("duration")),
        video={"width": video.get("width"), "height": video.get("height"),
               "avg_fps": number(video.get("avg_frame_rate")),
               "duration_s": number(video.get("duration"))},
        has_audio_stream=bool(audio),
        audio={"duration_s": number(audio.get("duration"))} if audio else None,
        decode="incomplete",
    )
    cmd = ["ffmpeg", "-nostdin", "-hide_banner", "-nostats", "-loglevel", "info",
           "-xerror", "-abort_on", "empty_output_stream", *source,
           "-map", f"0:{video['index']}", "-vf", "blackdetect=d=0.5,freezedetect=n=-60dB:d=1"]
    if audio:
        cmd.extend(["-map", f"0:{audio['index']}", "-af", "ebur128=peak=true:framelog=verbose"])
    log = run(*cmd, "-f", "null", "-").stderr
    report["decode"] = "completed"
    if audio:
        report["audio"].update(measure_audio(log))

    black = []
    frozen = []
    for line in log.splitlines():
        if line.startswith("[Parsed_blackdetect_"):
            match = re.search(r"black_start:(\S+) black_end:(\S+)", line)
            if match:
                black.append({"start_s": number(match[1]), "end_s": number(match[2])})
        elif line.startswith("[Parsed_freezedetect_"):
            if "freeze_start:" in line:
                frozen.append({"start_s": number(line.split()[-1]), "end_s": None})
            elif "freeze_end:" in line and frozen:
                frozen[-1]["end_s"] = number(line.split()[-1])
    report.update(black_intervals=black, freeze_intervals=frozen,
                  note="Review only. Intentional black frames or stills may trigger detection. "
                       "Null means unknown or unavailable. A freeze without an end may run to EOF.")


if __name__ == "__main__":
    result = {"decode": "not_started"}
    try:
        if len(sys.argv) != 2:
            raise ValueError("Usage: python3 scripts/check_video.py INPUT")
        inspect(Path(sys.argv[1]), result)
    except OSError as exc:
        result["error"] = exc.strerror or "Could not read input or run ffprobe/ffmpeg"
    except (ValueError, RuntimeError) as exc:
        result["error"] = str(exc)
    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    sys.exit(1 if "error" in result else 0)
