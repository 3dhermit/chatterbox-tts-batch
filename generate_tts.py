#!/usr/bin/env python3
"""
Batch-generate voice-cloned MP3s from a tts-script.txt using local ComfyUI
and the FL ChatterBox workflow in workflows/chatterbox-voice-clone-slow.json.

Each '--- header ---' section becomes <out>/<header>.mp3.
Existing files are skipped unless --force.

Usage:
  python generate_tts.py
  python generate_tts.py --force
  python generate_tts.py s1-orient.hs_01 quiz-1_01
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
HEAD_RE = re.compile(r"^\s*---\s*(\S+)\s*---\s*$")
TEXT_SLOT, PREFIX_SLOT, KEEP_SLOT = "4.text", "5.filename_prefix", "4.keep_model_loaded"


def find_comfy() -> Path:
    env = os.environ.get("COMFY_EXE")
    if env:
        return Path(env)
    which = shutil.which("comfy")
    if which:
        return Path(which)
    win = Path.home() / "AppData/Roaming/uv/tools/comfy-cli/Scripts/comfy.exe"
    if win.exists():
        return win
    raise SystemExit(
        "comfy CLI not found. Install with:  uv tool install comfy-cli\n"
        "Or set COMFY_EXE to the comfy executable."
    )


def find_comfy_out() -> Path:
    env = os.environ.get("COMFY_OUTPUT_DIR")
    if env:
        return Path(env)
    shared = Path("D:/Comfy-Desktop/ComfyUI-Shared/output")
    if shared.exists():
        return shared
    raise SystemExit(
        "Set COMFY_OUTPUT_DIR to ComfyUI's output folder "
        "(the directory SaveAudio writes into)."
    )


def parse_sections(script: Path) -> tuple[list[str], dict[str, str]]:
    order, sections, header, buf = [], {}, None, []
    for line in script.read_text(encoding="utf-8").splitlines():
        m = HEAD_RE.match(line)
        if m:
            if header is not None:
                sections[header] = "\n".join(buf).strip()
                order.append(header)
            header, buf = m.group(1), []
        elif header is not None:
            buf.append(line)
    if header is not None:
        sections[header] = "\n".join(buf).strip()
        order.append(header)
    return order, sections


def comfy(exe: Path, *args: str) -> dict:
    r = subprocess.run([str(exe), *args], capture_output=True, text=True)
    try:
        env = json.loads(r.stdout or "{}")
    except json.JSONDecodeError as e:
        raise RuntimeError(f"comfy {args[0]} returned no JSON: {r.stdout[:200]} {r.stderr[:200]}") from e
    if r.returncode != 0 or not env.get("ok", True):
        err = (env.get("error") or {}).get("message") or r.stderr.strip() or r.stdout.strip()
        raise RuntimeError(f"comfy {' '.join(args[:2])} failed: {err}")
    return env["data"]


def gen(exe: Path, workflow: Path, comfy_out: Path, out_dir: Path, header: str, text: str) -> Path:
    tmp = HERE / f".tts-wf-{header}.json"
    d = comfy(
        exe,
        "workflow",
        "set-slot",
        str(workflow),
        f"{TEXT_SLOT}={json.dumps(text)}",
        f"{PREFIX_SLOT}=tts/{header}",
        f"{KEEP_SLOT}=true",
        "--stdout",
    )
    tmp.write_text(json.dumps(d["workflow_json"]), encoding="utf-8")
    try:
        d = comfy(exe, "run", "--workflow", str(tmp), "--no-notify")
        d = comfy(exe, "jobs", "wait", d["prompt_id"], "--timeout", "600")
        job = d["jobs"][0]
        if job["status"] != "completed" or not job.get("ok"):
            raise RuntimeError(f"job {job['status']} for {header}: {job}")
        url = job["outputs"][0]
        q = parse_qs(urlparse(url).query)
        src = comfy_out / q["subfolder"][0] / q["filename"][0]
        if not src.exists():
            raise RuntimeError(f"output file missing: {src}")
        dst = out_dir / f"{header}.mp3"
        shutil.move(str(src), str(dst))
        return dst
    finally:
        tmp.unlink(missing_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser(description="Batch ChatterBox TTS from a --- header --- script.")
    ap.add_argument("headers", nargs="*", help="Only these section headers (default: all)")
    ap.add_argument("--force", action="store_true", help="Regenerate even if the mp3 exists")
    ap.add_argument("--script", type=Path, default=HERE / "tts-script.txt")
    ap.add_argument("--workflow", type=Path, default=HERE / "workflows/chatterbox-voice-clone-slow.json")
    ap.add_argument("--out", type=Path, default=HERE / "out")
    ap.add_argument("--comfy", type=Path, default=None)
    ap.add_argument("--comfy-out", type=Path, default=None)
    args = ap.parse_args()

    script = args.script
    if not script.exists():
        raise SystemExit(f"script not found: {script}\nCopy tts-script.example.txt to tts-script.txt and edit.")
    workflow = args.workflow
    if not workflow.exists():
        raise SystemExit(f"workflow not found: {workflow}")
    exe = args.comfy or find_comfy()
    comfy_out = args.comfy_out or find_comfy_out()
    args.out.mkdir(parents=True, exist_ok=True)

    order, sections = parse_sections(script)
    if args.headers:
        unknown = set(args.headers) - set(order)
        if unknown:
            print(f"unknown headers: {sorted(unknown)}", file=sys.stderr)
            sys.exit(2)
    sel = [h for h in order if not args.headers or h in args.headers]
    todo = [h for h in sel if args.force or not (args.out / f"{h}.mp3").exists()]
    skipped = [h for h in sel if h not in todo]
    print(f"sections={len(order)} selected={len(sel)} todo={len(todo)} skipped(existing)={len(skipped)}")
    t0 = time.time()
    failures = []
    for i, h in enumerate(todo, 1):
        t1 = time.time()
        print(f"[{i}/{len(todo)}] {h} ...", flush=True)
        try:
            dst = gen(exe, workflow, comfy_out, args.out, h, sections[h])
            print(f"    -> {dst.name} ({dst.stat().st_size / 1024:.0f} KB, {time.time() - t1:.0f}s)", flush=True)
        except Exception as e:
            print(f"    !! FAILED {h}: {e}", file=sys.stderr, flush=True)
            failures.append(h)
    print(f"done: ok={len(todo) - len(failures)} failed={len(failures)} total={time.time() - t0:.0f}s")
    if failures:
        print(f"failed: {failures}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
