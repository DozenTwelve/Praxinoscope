#!/usr/bin/env python3
"""Experiment runner (prototype of prax.py run): draw jobs from a JSON list with Codex's built-in image tool.

    python3 gen.py jobs.json [parallel=3]

A job: {"id", "kind": "sprite"|"bg", "subject", "refs": [[path, role], ...], "out": path}
The prompt is: GEN + the kind's frame + subject + the style paragraphs of style/STYLE.md + one line per reference.
Skips jobs whose output exists. Each call runs in its own empty temp dir; log.tsv gets one row per call.
"""
import json, os, re, shutil, subprocess, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
STYLE_MD = open(os.path.join(HERE, "style/STYLE.md")).read()


def section(title):
    return re.search(rf"## {title}[^\n]*\n\n(.+?)(?:\n\n## |\Z)", STYLE_MD, re.S).group(1).strip()


STYLE, BG = section("风格段"), section("背景段")
GEN = "Use your built-in image generation tool (not code, not SVG, not by editing pixels) to draw ONE image and save it as out.png in the current directory. "
FRAME = {
    "sprite": "A visual-novel character sprite: portrait format 2:3, the character seen from the waist up, facing the viewer, "
              "a little space above the head, the body cut off by the bottom edge. Transparent background with a real "
              "alpha channel: nothing behind the character, no floor, no shadow. ",
    "bg": "A visual-novel background: landscape format 16:9, eye-level view, the middle of the picture left open for "
          "characters to stand in front of it. ",
    "cg": "A visual-novel event illustration (CG): landscape format 16:9, a full scene with the characters in their setting, "
          "framed like a film still. ",
}
TAIL = " Reply with the saved file path and nothing else."
lock = threading.Lock()


def prompt(job):
    refs = " ".join(f"Attached picture ref{i + 1}.png: {role}." for i, (_, role) in enumerate(job.get("refs", [])))
    return (GEN + FRAME[job["kind"]] + "Subject: " + job["subject"] + " Style: " + STYLE
            + (" " + BG if job["kind"] in ("bg", "cg") else "") + " " + refs + TAIL)


def run(job):
    out = os.path.join(HERE, job["out"])
    if os.path.exists(out):
        return
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        args = ["codex", "exec", "--skip-git-repo-check", "--sandbox", "workspace-write", "--json"]
        for i, (path, _) in enumerate(job.get("refs", [])):
            shutil.copy(os.path.join(HERE, path), os.path.join(tmp, f"ref{i + 1}.png"))
            args.append(f"--image=ref{i + 1}.png")
        t = time.time()
        p = subprocess.run(args + [prompt(job)], cwd=tmp, capture_output=True, text=True,
                           stdin=subprocess.DEVNULL, timeout=900)
        usage = next((json.dumps(json.loads(l).get("usage", {})) for l in p.stdout.splitlines()
                      if '"turn.completed"' in l), "")
        ok = os.path.exists(os.path.join(tmp, "out.png"))
        if ok:
            shutil.move(os.path.join(tmp, "out.png"), out)
    with lock, open(os.path.join(HERE, "log.tsv"), "a") as f:
        err = "" if ok else (p.stderr or p.stdout)[-300:].replace("\n", " ")
        f.write(f"{time.strftime('%m-%d %H:%M:%S')}\t{job['id']}\t{'ok' if ok else 'FAIL'}\t{time.time() - t:.0f}s\t{usage}\t{err}\n")
    print(job["id"], "ok" if ok else "FAIL", flush=True)


if __name__ == "__main__":
    jobs = json.load(open(sys.argv[1]))
    with ThreadPoolExecutor(int(sys.argv[2]) if len(sys.argv) > 2 else 3) as ex:
        list(ex.map(run, jobs))
