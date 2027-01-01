#!/usr/bin/env python3
"""Join SRT cues to a single-track edit list. Write a review index to stdout."""
import argparse
import csv
from fractions import Fraction
from pathlib import Path
import re
import sys


STAMP = r"\d+:[0-5]\d:[0-5]\d[,.]\d{3}"
TIMING = re.compile(rf"({STAMP})\s*-->\s*({STAMP})(?:\s+.*)?")


def cue_frame(text, fps):
    h, m, s, ms = map(int, re.split(r"[:,.]", text))
    return round(((3600*h + 60*m + s)*1000 + ms) * fps / 1000)


def frame(text, fps):
    text = text.strip()
    if text.isdecimal():
        return int(text)
    if re.fullmatch(r"\d+:[0-5]\d:[0-5]\d:\d+", text) and fps.denominator == 1:
        h, m, s, f = map(int, text.split(":"))
        if f < fps:
            return (3600*h + 60*m + s)*int(fps) + f
    raise ValueError(f"无效帧号 {text!r}。非整数帧率请用从零开始的整数帧号。")


def read_shots(path, fps):
    result, seen = [], set()
    with path.open(encoding="utf-8-sig", newline="") as source:
        rows = csv.DictReader(source)
        if not {"镜号", "入点", "出点（不含）"}.issubset(rows.fieldnames or []):
            raise ValueError("镜头表需要三列：镜号、入点、出点（不含）")
        for row in rows:
            key = (row["镜号"] or "").strip()
            start = frame(row["入点"] or "", fps)
            end = frame(row["出点（不含）"] or "", fps)
            if not key or key in seen or start >= end:
                raise ValueError(f"第 {rows.line_num} 行镜号为空、重复或时长错误")
            if start != (result[-1][1] if result else 0):
                raise ValueError(f"镜头 {key} 前有断档、重叠或顺序错误。请使用从零开始的主画面表。")
            result.append((start, end, key))
            seen.add(key)
    if not result:
        raise ValueError("镜头表为空")
    return result


def safe_cell(text):
    # Keep imported subtitles and IDs from becoming spreadsheet formulas.
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def build_index(path, shots, fps):
    blocks = re.split(r"\n[ \t]*\n+", path.read_text(encoding="utf-8-sig").strip())
    results, ids = [], set()
    for i, block in enumerate(blocks, 1):
        lines = block.splitlines()
        timing = TIMING.fullmatch(lines[1].strip()) if len(lines) >= 3 else None
        if not timing or not lines[0].strip().isdecimal() or lines[0].strip() in ids:
            raise ValueError(f"SRT 第 {i} 段编号、正文或时间格式不正确")
        uid = lines[0].strip()
        ids.add(uid)
        start, end = (cue_frame(x, fps) for x in timing.groups())
        if start >= end or end > shots[-1][1]:
            raise ValueError(f"字幕 {uid} 在取整后为空、倒置或超出主画面")
        spans = [(a, name) for a, b, name in shots if start < b and a < end]
        results.append([uid, *timing.groups(), safe_cell(" ".join(lines[2:])),
                        safe_cell(" / ".join(name for _, name in spans)),
                        " / ".join(str(a) for a, _ in spans if start < a)])
    return results


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("shots", type=Path)
    p.add_argument("subtitles", type=Path)
    p.add_argument("--fps", required=True, help="timeline rate, e.g. 25 or 30000/1001")
    args = p.parse_args()
    try:
        fps = Fraction(args.fps)
        if fps <= 0:
            raise ValueError("帧率必须大于零")
        shots = read_shots(args.shots, fps)
        data = build_index(args.subtitles, shots, fps)
    except (OSError, ValueError, ZeroDivisionError, csv.Error) as exc:
        p.error(str(exc))
    sys.stdout.reconfigure(encoding="utf-8-sig", newline="")
    writer = csv.writer(sys.stdout)
    writer.writerow(["字幕编号", "字幕入点", "字幕出点", "字幕原文", "重叠镜号", "句内切点（帧）"])
    writer.writerows(data)


if __name__ == "__main__":
    main()
