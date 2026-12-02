# meeting-gap-alert

macOS helper that pops up a dialog when a Google Calendar meeting is starting and you’re likely to miss it — or need to switch.

It checks your calendar every 5 minutes (`:00`, `:05`, … `:55`) via the [`gws`](https://github.com/googleworkspace/cli) Google Workspace CLI and shows a modal alert (with sound) when the rules below match.

## Why it exists

Back-to-back meetings are hard to miss. What you *do* miss is the meeting after a stretch of focus time — or the overlapping one that means you should switch. This tool alerts for those cases (default) and can optionally alert for every real meeting.

## Modes

| Mode | Behaviour |
|------|-----------|
| `gaps` (default) | Popup after **>5 minutes** free, or when a meeting **overlaps** another real meeting |
| `all` | Popup for **every** real meeting at start (still skips work blockers) |

```bash
python3 check_meeting_gap.py --set-mode gaps
python3 check_meeting_gap.py --set-mode all
# one-off override:
python3 check_meeting_gap.py --list --mode all
```

Or at install time: `./install.sh --mode all`

## Alert rules

| Situation | Popup? |
|-----------|--------|
| **Work blocker** you own (you are the organizer, nobody else listed; or Focus Time) | Never — and it does not suppress the next real meeting |
| Meeting **someone else** owns (including invites with a hidden guest list) | Treated as a real meeting |
| `gaps` mode: after **>5 minutes** free | Yes |
| `gaps` mode: **overlaps** another real meeting | Yes (“switch?”) |
| `gaps` mode: back-to-back after another real meeting (≤5 min, no overlap) | No |
| `all` mode: any real (non-blocker) meeting | Yes |
| Declined / not responded / all-day / cancelled / free | Ignored |

## Requirements

- macOS
- Python 3
- [Homebrew](https://brew.sh) (recommended)
- [`googleworkspace-cli`](https://formulae.brew.sh/formula/googleworkspace-cli) (`gws`), signed in to the Google account that owns your calendar

**Cursor is not required.**

## Quick start

```bash
git clone https://github.com/<owner>/meeting-gap-alert.git
cd meeting-gap-alert
chmod +x install.sh uninstall.sh check_meeting_gap.py
./install.sh                 # default mode=gaps
# ./install.sh --mode all    # alert on every non-blocker meeting
python3 check_meeting_gap.py --force-popup   # optional test
```

(Use the clone URL from this repository’s green **Code** button.)

Full walkthrough (Homebrew, `gws` auth, troubleshooting): **[INSTALL.md](INSTALL.md)**.

## Useful commands

```bash
python3 check_meeting_gap.py --list
python3 check_meeting_gap.py --list --mode all
python3 check_meeting_gap.py --set-mode all
python3 check_meeting_gap.py --force-popup
python3 check_meeting_gap.py --dry-run --now "2026-12-02T14:00:10"
./uninstall.sh
launchctl list | grep meeting-gap
```

## How it runs

`install.sh` registers a per-user LaunchAgent (`com.meeting-gap-alert`) that runs `check_meeting_gap.py` on a 5-minute clock. Mode is stored in local `config.json` (see `config.example.json`). State and logs stay local and are gitignored.

## Privacy

- Calendar access is **read-only** when you use `gws auth login -s calendar --readonly`
- Credentials live in your machine’s `gws` config / keyring — nothing is sent to a third-party server by this project
- Each person installs and authenticates as themselves

## License

MIT — see [LICENSE](LICENSE).
