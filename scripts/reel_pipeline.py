#!/usr/bin/env python3
"""Qwenton-Reels deterministic pipeline helpers.

The renderer uses FFmpeg filter graphs and generated text files. No video model or
third-party Python package is required. Publishing is guarded and defaults to dry-run.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

W, H, FPS = 1080, 1920, 30
ROOT = Path(__file__).resolve().parents[1]


def slugify(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value.lower()).strip("-")
    return value[:72] or "reel-project"


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise SystemExit(f"Missing required file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"Invalid JSON in {path}: {exc}") from exc


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def init_project(topic: str, workdir: Path) -> None:
    workdir.mkdir(parents=True, exist_ok=True)
    story = {
        "title": topic[:80],
        "series": "Qwenton-Reels starter series",
        "episode": 1,
        "audience": "curious builders and founders",
        "tone": "clear, energetic, evidence-aware",
        "target_duration_seconds": 24,
        "hook": f"The overlooked idea behind: {topic}",
        "thesis": "Replace this starter thesis with the researcher's evidence-backed argument.",
        "beats": [
            {"id": "b01", "start": 0, "end": 4, "narration": "Start with the tension your audience already feels.", "on_screen_text": "The real problem", "visual_intent": "hook"},
            {"id": "b02", "start": 4, "end": 10, "narration": "Show the surprising shift that changes how we see it.", "on_screen_text": "Then the shift happened", "visual_intent": "contrast"},
            {"id": "b03", "start": 10, "end": 17, "narration": "Give one concrete example people can remember.", "on_screen_text": "One useful example", "visual_intent": "example"},
            {"id": "b04", "start": 17, "end": 24, "narration": "End with the practical takeaway and invite the next question.", "on_screen_text": "Try this next", "visual_intent": "payoff"},
        ],
        "caption_angle": "A practical takeaway from the story.",
        "call_to_action": "Follow for the next episode.",
        "sources": [],
        "assumptions": ["This is a starter template; research must replace placeholders before publishing."],
        "rights_notes": "Use only owned, licensed, or procedurally generated assets.",
        "next_episode_idea": "Test the takeaway on a different example.",
    }
    manifest = {
        "version": 1,
        "revision": 0,
        "canvas": {"width": W, "height": H, "fps": FPS},
        "duration_seconds": 24,
        "theme": {"background": "#0b1020", "foreground": "#f7f7fb", "accent": "#7c5cff"},
        "scenes": [
            {"id": "s01", "start": 0, "end": 4, "title": "The real problem", "body": topic[:90], "narration": "Start with the tension your audience already feels.", "visual": "gradient-card", "accent": "#7c5cff"},
            {"id": "s02", "start": 4, "end": 10, "title": "Then the shift happened", "body": "A different frame changes the decision.", "narration": "Show the surprising shift that changes how we see it.", "visual": "gradient-card", "accent": "#00c2a8"},
            {"id": "s03", "start": 10, "end": 17, "title": "One useful example", "body": "Make the abstract idea concrete.", "narration": "Give one concrete example people can remember.", "visual": "gradient-card", "accent": "#ffb547"},
            {"id": "s04", "start": 17, "end": 24, "title": "Try this next", "body": "Small action. Clear learning.", "narration": "End with the practical takeaway and invite the next question.", "visual": "gradient-card", "accent": "#ff5c8a"},
        ],
    }
    write_json(workdir / "story.json", story)
    (workdir / "story.md").write_text(f"# {topic}\n\nStarter project created by Qwenton-Reels. Replace placeholders with researched claims before publishing.\n", encoding="utf-8")
    write_json(workdir / "manifest.json", manifest)
    (workdir / "scene_notes.md").write_text("Starter manifest. The scene-engineer should refine this after research.\n", encoding="utf-8")
    print(f"Initialized {workdir}")


def validate_manifest(manifest: dict) -> list[str]:
    errors: list[str] = []
    canvas = manifest.get("canvas", {})
    if canvas.get("width") != W or canvas.get("height") != H:
        errors.append("canvas must be exactly 1080x1920")
    if canvas.get("fps") != FPS:
        errors.append("canvas.fps must be 30")
    duration = manifest.get("duration_seconds")
    if not isinstance(duration, (int, float)) or duration <= 0 or duration > 90:
        errors.append("duration_seconds must be between 0 and 90")
    scenes = manifest.get("scenes")
    if not scenes:
        errors.append("scenes must be a non-empty array")
        return errors
    previous_end = 0.0
    for scene in scenes:
        for key in ("id", "start", "end", "title", "body", "narration", "accent"):
            if key not in scene:
                errors.append(f"scene {scene.get('id', '?')} missing {key}")
        try:
            start, end = float(scene["start"]), float(scene["end"])
            if end <= start:
                errors.append(f"scene {scene.get('id', '?')} has non-positive duration")
            if start < previous_end - 0.01:
                errors.append(f"scene {scene.get('id', '?')} overlaps the previous scene")
            if start > previous_end + 0.01:
                errors.append(f"scene {scene.get('id', '?')} leaves a timing gap")
            previous_end = end
        except (KeyError, TypeError, ValueError):
            errors.append(f"scene {scene.get('id', '?')} has invalid timing")
    if abs(previous_end - float(duration)) > 0.05:
        errors.append("last scene end must equal duration_seconds")
    return errors


def ffmpeg_filter(manifest: dict, text_dir: Path) -> str:
    pieces: list[str] = []
    for index, scene in enumerate(manifest["scenes"]):
        duration = float(scene["end"]) - float(scene["start"])
        accent = scene.get("accent", manifest["theme"].get("accent", "#7c5cff")).lstrip("#")
        # Use textfile inputs to avoid shell/filter escaping problems.
        title_file = (text_dir / f"title_{index}.txt").as_posix()
        body_file = (text_dir / f"body_{index}.txt").as_posix()
        scene_id = scene.get("id", f"s{index+1:02d}")
        pieces.append(
            f"color=c=0x{accent}:s={W}x{H}:r={FPS}:d={duration:.3f},"
            f"format=yuv420p,fade=t=in:st=0:d=0.25,fade=t=out:st={max(duration-0.25, 0):.3f}:d=0.25,"
            f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:textfile='{title_file}':fontcolor=white:fontsize=78:line_spacing=12:x=(w-text_w)/2:y=650:enable='between(t,0,{duration:.3f})',"
            f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:textfile='{body_file}':fontcolor=white@0.92:fontsize=42:line_spacing=12:x=(w-text_w)/2:y=840:enable='between(t,0,{duration:.3f})',"
            f"drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='{scene_id}':fontcolor=white@0.6:fontsize=28:x=80:y=1700"
            f"[v{index}]"
        )
    return ";".join(pieces) + ";" + "".join(f"[v{i}]" for i in range(len(pieces))) + f"concat=n={len(pieces)}:v=1:a=0[vout]"


def render(workdir: Path) -> None:
    manifest = read_json(workdir / "manifest.json")
    errors = validate_manifest(manifest)
    if errors:
        raise SystemExit("Manifest validation failed:\n- " + "\n- ".join(errors))
    if not shutil.which("ffmpeg"):
        raise SystemExit("FFmpeg is required but was not found in PATH")
    text_dir = workdir / ".render_text"
    text_dir.mkdir(exist_ok=True)
    for index, scene in enumerate(manifest["scenes"]):
        (text_dir / f"title_{index}.txt").write_text(str(scene["title"]), encoding="utf-8")
        (text_dir / f"body_{index}.txt").write_text(str(scene["body"]), encoding="utf-8")
    output = workdir / "render.mp4"
    filter_script = workdir / "filtergraph.txt"
    filter_script.write_text(ffmpeg_filter(manifest, text_dir), encoding="utf-8")
    cmd = ["ffmpeg", "-y", "-filter_complex_script", str(filter_script), "-map", "[vout]", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)]
    proc = subprocess.run(cmd, text=True, capture_output=True)
    log = (proc.stdout or "") + "\n" + (proc.stderr or "")
    (workdir / "ffmpeg.log").write_text(log, encoding="utf-8")
    if proc.returncode != 0:
        raise SystemExit(f"FFmpeg failed; see {workdir / 'ffmpeg.log'}")
    captions = []
    for i, scene in enumerate(manifest["scenes"], 1):
        def ts(seconds: float) -> str:
            whole = int(seconds)
            millis = int(round((seconds - whole) * 1000))
            return f"{whole//3600:02d}:{(whole%3600)//60:02d}:{whole%60:02d},{millis:03d}"
        captions.append(f"{i}\n{ts(float(scene['start']))} --> {ts(float(scene['end']))}\n{scene['title']}\n")
    (workdir / "captions.srt").write_text("\n".join(captions), encoding="utf-8")
    render_report = {
        "status": "RENDERED",
        "manifest_sha256": sha256(workdir / "manifest.json"),
        "width": W, "height": H, "fps": FPS,
        "duration_seconds": manifest["duration_seconds"],
        "scene_count": len(manifest["scenes"]),
        "caption_count": len(captions),
        "warnings": [],
        "artifacts": {"video": str(output), "captions": str(workdir / "captions.srt"), "log": str(workdir / "ffmpeg.log")},
    }
    write_json(workdir / "render_report.json", render_report)
    print(json.dumps(render_report, indent=2))


def probe_duration(path: Path) -> float | None:
    if not shutil.which("ffprobe"):
        return None
    proc = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)], text=True, capture_output=True)
    try:
        return float(proc.stdout.strip())
    except ValueError:
        return None


def qa(workdir: Path) -> None:
    manifest = read_json(workdir / "manifest.json")
    report_path = workdir / "render_report.json"
    report = read_json(report_path)
    checks = []
    defects = []
    errors = validate_manifest(manifest)
    checks.append({"name": "manifest", "status": "PASS" if not errors else "FAIL", "evidence": errors or "valid"})
    if errors:
        defects.extend({"severity": "high", "check": "manifest", "evidence": e, "fix": "scene-engineer must repair manifest"} for e in errors)
    video = workdir / "render.mp4"
    duration = probe_duration(video) if video.exists() else None
    ok_video = video.exists() and video.stat().st_size > 1000 and duration is not None
    checks.append({"name": "render artifact", "status": "PASS" if ok_video else "FAIL", "evidence": {"exists": video.exists(), "bytes": video.stat().st_size if video.exists() else 0, "duration": duration}})
    if not ok_video:
        defects.append({"severity": "high", "check": "render artifact", "evidence": "render.mp4 missing, too small, or ffprobe could not read it", "fix": "render-operator must rerender"})
    duration_ok = duration is not None and abs(duration - float(manifest["duration_seconds"])) <= 0.25
    checks.append({"name": "duration", "status": "PASS" if duration_ok else "FAIL", "evidence": {"expected": manifest["duration_seconds"], "actual": duration}})
    if not duration_ok:
        defects.append({"severity": "medium", "check": "duration", "evidence": duration, "fix": "align scene timing and output duration"})
    report_ok = report.get("status") == "RENDERED" and not report.get("warnings")
    checks.append({"name": "render report", "status": "PASS" if report_ok else "FAIL", "evidence": report})
    if not report_ok:
        defects.append({"severity": "medium", "check": "render report", "evidence": report, "fix": "resolve renderer warnings"})
    status = "PASS" if not defects else "FAIL"
    qa_report = {"status": status, "checks": checks, "defects": defects, "evidence": {"video": str(video), "manifest": str(workdir / "manifest.json")}, "revision_required": bool(defects), "next_action": "release/publish" if status == "PASS" else "scene-engineer"}
    write_json(workdir / "qa_report.json", qa_report)
    lines = [f"# QA: {status}", "", *[f"- {c['name']}: {c['status']}" for c in checks], ""]
    if defects:
        lines += ["## Defects", *[f"- **{d['severity']}** {d['check']}: {d['evidence']} — fix: {d['fix']}" for d in defects]]
    else:
        lines.append("All automated release gates passed. Review sampled frames before publishing.")
    (workdir / "qa_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(qa_report, indent=2))
    if status != "PASS":
        raise SystemExit(2)


def graph_request(url: str, params: dict, token: str) -> dict:
    body = urllib.parse.urlencode({**params, "access_token": token}).encode()
    request = urllib.request.Request(url, data=body, method="POST")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode())


def publish(workdir: Path, dry_run: bool) -> None:
    qa_report = read_json(workdir / "qa_report.json")
    if qa_report.get("status") != "PASS":
        raise SystemExit("Refusing to publish: qa_report.json is not PASS")
    video = workdir / "render.mp4"
    if not video.exists():
        raise SystemExit("Refusing to publish: render.mp4 is missing")
    story = read_json(workdir / "story.json") if (workdir / "story.json").exists() else {}
    caption = story.get("caption_angle", "A practical idea, explained clearly.") + "\n\n" + story.get("call_to_action", "Follow for the next episode.")
    hashtags = ["#business", "#founders", "#startups", "#buildinpublic", "#reels"]
    payload = {"account_id": os.getenv("INSTAGRAM_USER_ID", "not-configured"), "video_sha256": sha256(video), "caption": caption, "keywords": ["business", "startup", "founder", "strategy"], "hashtags": hashtags, "alt_text": story.get("title", "Educational business Reel"), "publish_mode": "dry-run" if dry_run else "live", "confirmation_required": os.getenv("REQUIRE_PUBLISH_CONFIRMATION", "true").lower() == "true", "status": "READY"}
    write_json(workdir / "publish_payload.json", payload)
    if dry_run:
        print(json.dumps(payload, indent=2))
        return
    if os.getenv("INSTAGRAM_PUBLISH_ENABLED", "false").lower() != "true":
        raise SystemExit("Publishing is disabled. Set INSTAGRAM_PUBLISH_ENABLED=true only after reviewing the dry-run payload.")
    if os.getenv("REQUIRE_PUBLISH_CONFIRMATION", "true").lower() == "true" and os.getenv("QWENTON_PUBLISH_CONFIRM", "").lower() != "yes":
        raise SystemExit("Publishing requires QWENTON_PUBLISH_CONFIRM=yes after reviewing publish_payload.json")
    token = os.getenv("INSTAGRAM_ACCESS_TOKEN")
    user_id = os.getenv("INSTAGRAM_USER_ID")
    video_url = os.getenv("INSTAGRAM_VIDEO_URL")
    if not token or not user_id or not video_url:
        raise SystemExit("Live publishing requires INSTAGRAM_ACCESS_TOKEN, INSTAGRAM_USER_ID, and a public INSTAGRAM_VIDEO_URL")
    graph = "https://graph.facebook.com/v24.0"
    container = graph_request(f"{graph}/{user_id}/media", {"media_type": "REELS", "video_url": video_url, "caption": caption}, token)
    creation_id = container.get("id")
    if not creation_id:
        raise SystemExit(f"Instagram container creation failed: {container}")
    for _ in range(12):
        time.sleep(5)
        request = urllib.request.Request(f"{graph}/{creation_id}?fields=status_code,status&access_token={urllib.parse.quote(token)}")
        with urllib.request.urlopen(request, timeout=30) as response:
            status = json.loads(response.read().decode())
        if status.get("status_code") == "FINISHED":
            break
        if status.get("status_code") in {"ERROR", "EXPIRED"}:
            raise SystemExit(f"Instagram processing failed: {status}")
    published = graph_request(f"{graph}/{user_id}/media_publish", {"creation_id": creation_id}, token)
    payload.update({"status": "PUBLISHED", "container_id": creation_id, "publish_response": published})
    write_json(workdir / "publish_payload.json", payload)
    print(json.dumps(payload, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser(description="Qwenton-Reels deterministic pipeline")
    sub = parser.add_subparsers(dest="command", required=True)
    init = sub.add_parser("init"); init.add_argument("--topic", required=True); init.add_argument("--workdir", default=None)
    for name in ("render", "qa"):
        cmd = sub.add_parser(name); cmd.add_argument("--workdir", required=True)
    pub = sub.add_parser("publish"); pub.add_argument("--workdir", required=True); pub.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.command == "init":
        workdir = Path(args.workdir) if args.workdir else ROOT / "work" / slugify(args.topic)
        init_project(args.topic, workdir)
    elif args.command == "render":
        render(Path(args.workdir))
    elif args.command == "qa":
        qa(Path(args.workdir))
    elif args.command == "publish":
        publish(Path(args.workdir), args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
