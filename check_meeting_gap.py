#!/usr/bin/env python3
"""Alert at the start of accepted Google Calendar meetings that have a >5 min gap before them."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

DIR = Path(__file__).resolve().parent
STATE_PATH = DIR / "state.json"
CONFIG_PATH = DIR / "config.json"
LOG_PATH = DIR / "check.log"
GAP_MINUTES = 5
GRACE_SECONDS = 300  # cover up to next 5-minute poll (and short sleep delays)
POLL_LOOKAHEAD = timedelta(hours=12)
SOUND = "/System/Library/Sounds/Glass.aiff"
MODES = ("gaps", "all")
DEFAULT_MODE = "gaps"


def find_gws() -> str:
    """Resolve gws on PATH, then common Homebrew locations."""
    which = subprocess.run(["/usr/bin/which", "gws"], capture_output=True, text=True)
    if which.returncode == 0 and which.stdout.strip():
        return which.stdout.strip()
    for candidate in ("/opt/homebrew/bin/gws", "/usr/local/bin/gws"):
        if Path(candidate).is_file():
            return candidate
    raise RuntimeError(
        "gws not found. Install the Google Workspace CLI and ensure it is on your PATH."
    )


GWS = find_gws()


def log(msg: str) -> None:
    line = f"{datetime.now().isoformat(timespec='seconds')} {msg}"
    try:
        with LOG_PATH.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def parse_gws_stdout(stdout: str) -> Any:
    lines = stdout.strip().splitlines()
    if lines and lines[0].startswith("Using keyring"):
        lines = lines[1:]
    text = "\n".join(lines).strip()
    if not text:
        raise RuntimeError("empty gws output")
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text)
    return json.loads(text)


def gws_json(args: list[str]) -> Any:
    proc = subprocess.run(
        [GWS, *args, "--format", "json"],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or f"gws exit {proc.returncode}")
    return parse_gws_stdout(proc.stdout)


def load_state() -> dict[str, Any]:
    if not STATE_PATH.exists():
        return {"alerted": {}}
    try:
        data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"alerted": {}}
    if not isinstance(data.get("alerted"), dict):
        data["alerted"] = {}
    return data


def save_state(state: dict[str, Any]) -> None:
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def prune_alerted(state: dict[str, Any], now: datetime) -> None:
    cutoff = (now - timedelta(days=2)).isoformat()
    state["alerted"] = {
        eid: ts for eid, ts in state["alerted"].items() if isinstance(ts, str) and ts >= cutoff
    }


def parse_dt(value: str, tz: ZoneInfo) -> datetime:
    # Google returns RFC3339 with offset or Z
    if value.endswith("Z"):
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    else:
        dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=tz)
    return dt.astimezone(tz)


def self_response(event: dict[str, Any]) -> str | None:
    for attendee in event.get("attendees") or []:
        if attendee.get("self"):
            return attendee.get("responseStatus")
    return None


def counts_as_meeting(event: dict[str, Any]) -> bool:
    if event.get("status") == "cancelled":
        return False
    if event.get("eventType") in {"workingLocation", "birthday", "fromGmail"}:
        return False
    start = event.get("start") or {}
    end = event.get("end") or {}
    if "dateTime" not in start or "dateTime" not in end:
        return False  # all-day
    if event.get("transparency") == "transparent":
        return False

    status = self_response(event)
    if status is None:
        # Self-organized / no RSVP row — treat as attending
        organizer = event.get("organizer") or {}
        creator = event.get("creator") or {}
        if organizer.get("self") or creator.get("self") or not event.get("attendees"):
            return True
        return False

    return status in {"accepted", "tentative"}


def is_work_blocker(event: dict[str, Any]) -> bool:
    """True for personal work/focus blocks you own.

    A blocker is an event you organise (organizer.self), with nobody else listed,
    or a Focus Time block. Meetings someone else owns are never blockers — even
    when the guest list is hidden and only you appear in attendees.
    """
    if event.get("eventType") == "focusTime":
        return True
    organizer = event.get("organizer") or {}
    if not organizer.get("self"):
        return False
    others = [a for a in (event.get("attendees") or []) if not a.get("self")]
    return len(others) == 0


def meet_link(event: dict[str, Any]) -> str | None:
    conf = event.get("conferenceData") or {}
    for ep in conf.get("entryPoints") or []:
        if ep.get("entryPointType") == "video" and ep.get("uri"):
            return ep["uri"]
    loc = (event.get("hangoutLink") or "").strip()
    return loc or None


def fetch_events(now: datetime, tz: ZoneInfo) -> list[dict[str, Any]]:
    # Start of local day so earlier accepted meetings correctly fill gaps
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    time_min = day_start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    time_max = (now + POLL_LOOKAHEAD).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    data = gws_json(
        [
            "calendar",
            "events",
            "list",
            "--params",
            json.dumps(
                {
                    "calendarId": "primary",
                    "timeMin": time_min,
                    "timeMax": time_max,
                    "singleEvents": True,
                    "orderBy": "startTime",
                    "maxResults": 100,
                }
            ),
        ]
    )
    items = data.get("items") or []
    meetings: list[dict[str, Any]] = []
    for ev in items:
        if not counts_as_meeting(ev):
            continue
        start = parse_dt(ev["start"]["dateTime"], tz)
        end = parse_dt(ev["end"]["dateTime"], tz)
        meetings.append(
            {
                "id": ev["id"],
                "summary": ev.get("summary") or "(no title)",
                "start": start,
                "end": end,
                "link": meet_link(ev),
                "htmlLink": ev.get("htmlLink"),
                "solo_blocker": is_work_blocker(ev),
            }
        )
    meetings.sort(key=lambda m: m["start"])
    return meetings


def alertable_meetings(meetings: list[dict[str, Any]], mode: str = DEFAULT_MODE) -> list[dict[str, Any]]:
    """Select meetings that should popup.

    Work blockers you own never get a popup and never count toward gap/back-to-back.

    mode=gaps (default): after >5m free, or overlapping another real meeting.
    mode=all: every real (non-blocker) meeting at start.
    """
    gap = timedelta(minutes=GAP_MINUTES)
    out: list[dict[str, Any]] = []
    prev_end: datetime | None = None
    for m in meetings:
        if m.get("solo_blocker"):
            # Owned work/focus block — ignore for alerts and for previous-meeting timing
            continue

        reason: str | None = None
        if mode == "all":
            reason = "meeting"
        elif prev_end is None:
            # First real meeting of the day (or after only owned blocks) — treat as a gap
            reason = "gap"
        elif m["start"] < prev_end:
            # Starts while another real meeting is still running
            reason = "overlap"
        elif (m["start"] - prev_end) > gap:
            reason = "gap"
        # else: back-to-back or short break after a real meeting (<=5m) — no popup

        if reason:
            tagged = dict(m)
            tagged["reason"] = reason
            out.append(tagged)

        if prev_end is None or m["end"] > prev_end:
            prev_end = m["end"]
    return out


def load_mode(cli_mode: str | None) -> str:
    if cli_mode:
        return cli_mode
    if CONFIG_PATH.exists():
        try:
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            mode = str(data.get("mode", DEFAULT_MODE)).strip().lower()
            if mode in MODES:
                return mode
        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            pass
    return DEFAULT_MODE


def save_mode(mode: str) -> None:
    CONFIG_PATH.write_text(json.dumps({"mode": mode}, indent=2) + "\n", encoding="utf-8")


def due_now(meeting: dict[str, Any], now: datetime) -> bool:
    start = meeting["start"]
    if now < start:
        return False
    return (now - start).total_seconds() <= GRACE_SECONDS


def show_popup(meeting: dict[str, Any], dry_run: bool) -> None:
    reason = meeting.get("reason") or "gap"
    if reason == "overlap":
        title = "Overlapping meeting — switch?"
        hint = "This overlaps another meeting you're in."
    elif reason == "meeting":
        title = "Meeting starting now"
        hint = "A meeting on your calendar is starting."
    else:
        title = "Meeting starting now"
        hint = "You had free time before this — don't miss it."

    summary = meeting["summary"]
    body_lines = [
        summary,
        hint,
        f"Started: {meeting['start'].strftime('%H:%M')}",
    ]
    if meeting.get("link"):
        body_lines.append(meeting["link"])
    body = "\n".join(body_lines)

    if dry_run:
        print(f"[dry-run] would popup:\n  {title}\n  {body}")
        return

    # Escape for AppleScript string
    def esc(s: str) -> str:
        return s.replace("\\", "\\\\").replace('"', '\\"')

    script = f'''
tell application "System Events"
    activate
end tell
display dialog "{esc(body)}" with title "{esc(title)}" buttons {{"OK"}} default button "OK" with icon caution giving up after 300
'''
    subprocess.Popen(["/usr/bin/afplay", SOUND], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(["/usr/bin/osascript", "-e", script], check=False)


def resolve_timezone() -> ZoneInfo:
    try:
        settings = gws_json(
            [
                "calendar",
                "settings",
                "get",
                "--params",
                json.dumps({"setting": "timezone"}),
            ]
        )
        tz_name = settings.get("value") or "UTC"
    except Exception:
        tz_name = "UTC"
    try:
        return ZoneInfo(tz_name)
    except Exception:
        return ZoneInfo("UTC")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Popup at start for gap/overlap or all non-blocker accepted meetings"
    )
    parser.add_argument("--dry-run", action="store_true", help="Print actions; no popup / no state write")
    parser.add_argument("--list", action="store_true", help="List alertable meetings for today and exit")
    parser.add_argument(
        "--mode",
        choices=sorted(MODES),
        help="gaps=after free time or overlap (default); all=every non-blocker meeting",
    )
    parser.add_argument(
        "--set-mode",
        choices=sorted(MODES),
        help="Save mode to config.json for the LaunchAgent and exit",
    )
    parser.add_argument(
        "--now",
        help="ISO timestamp override for testing (local or offset)",
    )
    parser.add_argument("--force-popup", action="store_true", help="Show popup for first alertable meeting (test)")
    args = parser.parse_args()

    try:
        if args.set_mode:
            save_mode(args.set_mode)
            print(f"Saved mode={args.set_mode} to {CONFIG_PATH}")
            return 0

        mode = load_mode(args.mode)
        tz = resolve_timezone()
        if args.now:
            raw = args.now
            if raw.endswith("Z"):
                now = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone(tz)
            else:
                parsed = datetime.fromisoformat(raw)
                now = parsed.replace(tzinfo=tz) if parsed.tzinfo is None else parsed.astimezone(tz)
        else:
            now = datetime.now(tz)

        meetings = fetch_events(now, tz)
        alerts = alertable_meetings(meetings, mode=mode)

        if args.list:
            solos = [m for m in meetings if m.get("solo_blocker")]
            reals = [m for m in meetings if not m.get("solo_blocker")]
            print(f"Now: {now.isoformat()} ({tz})")
            print(f"Mode: {mode}")
            print(f"Counting events: {len(meetings)} (real meetings: {len(reals)}, work blockers: {len(solos)})")
            if solos:
                print("Work blockers you own (never alert; ignored for gap/back-to-back):")
                for m in solos:
                    print(
                        f"  [blocker] {m['start'].strftime('%H:%M')}-{m['end'].strftime('%H:%M')}  {m['summary']}"
                    )
            label = "every non-blocker" if mode == "all" else f"gap >{GAP_MINUTES}m or overlap"
            print(f"Alertable ({label}): {len(alerts)}")
            for m in alerts:
                print(
                    f"  [{m['reason']:7}] {m['start'].strftime('%H:%M')}-{m['end'].strftime('%H:%M')}  {m['summary']}"
                )
            return 0

        state = load_state()
        prune_alerted(state, now)

        targets = [m for m in alerts if due_now(m, now)]
        if args.force_popup and not targets and alerts:
            # Test helper: pretend the next alertable meeting is due
            targets = [alerts[0]]

        for m in targets:
            eid = m["id"]
            if eid in state["alerted"] and not args.force_popup:
                continue
            log(f"alert: {m['start'].isoformat()} {m['summary']}")
            show_popup(m, dry_run=args.dry_run)
            if not args.dry_run:
                state["alerted"][eid] = now.isoformat()
                save_state(state)
            # One popup per poll tick keeps the dialog focused
            break

        return 0
    except Exception as exc:
        log(f"error: {exc}")
        if args.dry_run or args.list:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        # Quiet exit for launchd — next poll retries
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
