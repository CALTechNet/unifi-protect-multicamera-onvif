#!/usr/bin/env python3
"""Build an opt-in local playback buffer patch for Protect 7.4.114."""

import argparse
from decimal import Decimal
import hashlib
import json
from pathlib import Path


ASSET = "swai-7.4.46.js"
ORIGINAL_SHA256 = "ff37183b5a483f8b50a0202b673a9cb8e5ca02a25d8e01c7f90e74b52472451c"


def read_seconds(config: Path) -> Decimal:
    settings = json.loads(config.read_text(encoding="utf-8"), parse_int=Decimal, parse_float=Decimal)
    if not isinstance(settings, dict) or settings.keys() != {"live_buffer_seconds"}:
        raise ValueError("expected a JSON object containing live_buffer_seconds")
    seconds = settings["live_buffer_seconds"]
    if not isinstance(seconds, Decimal) or not Decimal("1.0") <= seconds <= Decimal("5.0"):
        raise ValueError("live_buffer_seconds must be a number between 1.0 and 5.0")
    return seconds


def patch_points(seconds: Decimal) -> list[tuple[str, str]]:
    target = format(seconds.normalize(), "f")
    recovery_limit = format((seconds + Decimal("1.1")).normalize(), "f")
    return [
        ("const i=this.forceLowLatency||this.isLocal?.6:3;",
         f"const i=this.isLocal?{recovery_limit}:(this.forceLowLatency?.6:3);"),
        ("let a=e||this.isLocal?.6:3;",
         f"let a=this.isLocal?{recovery_limit}:(e?.6:3);"),
        ("get bufferMax(){return .75*this.maxDelay}",
         f"get bufferMax(){{return this.isLocal?{target}:.75*this.maxDelay}}"),
        ("checkPlaybackRate(e){if(!this.video)return;let a=1;",
         "checkPlaybackRate(e){if(!this.video)return;"
         "if(this.isLocal){1!==this.video.playbackRate&&(this.video.playbackRate=1);return}let a=1;"),
        ("let e=this.video.buffered.start(0);e>0&&(this.video.currentTime=e),"
         "this.video.autoplay&&this.video.paused&&this.video.play()?.catch(()=>{})",
         "let e=this.video.buffered.start(0);"
         f"if(this.isLocal){{let t=this.video.buffered,r=t.length-1,a=t.end(r);e=t.start(r);"
         f"if(a-e<{target})return;e=a-{target}}}e>0&&(this.video.currentTime=e),"
         "this.video.autoplay&&this.video.paused&&this.video.play()?.catch(()=>{})"),
    ]


def patch_asset(source: bytes, seconds: Decimal) -> bytes:
    if hashlib.sha256(source).hexdigest() != ORIGINAL_SHA256:
        raise ValueError(f"expected the original Protect 7.4.114 {ASSET}")
    player = source.decode("utf-8")
    for original, replacement in patch_points(seconds):
        if player.count(original) != 1:
            raise ValueError("an expected player anchor was missing or ambiguous")
        player = player.replace(original, replacement, 1)
    return player.encode("utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--input", required=True, type=Path, help=f"original {ASSET}")
    parser.add_argument("--output", required=True, type=Path, help="new file to write for review")
    args = parser.parse_args()
    try:
        output = patch_asset(args.input.read_bytes(), read_seconds(args.config))
        with args.output.open("xb") as file:
            file.write(output)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Live buffer patch: {exc}\n")


if __name__ == "__main__":
    main()
