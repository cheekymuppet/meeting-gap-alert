# meeting-gap-alert

macOS helper that pops up a dialog when a Google Calendar meeting is starting and you’re likely to miss it — or need to switch.

It checks your calendar every 5 minutes (`:00`, `:05`, … `:55`) via the [`gws`](https://github.com/googleworkspace/cli) Google Workspace CLI and shows a modal alert (with sound) only when the rules below match.

## Why it exists

Back-to-back meetings are hard to miss. What you *do* miss is the meeting after a stretch of focus time — or the overlapping one that means you should switch. This tool alerts for those cases and stays quiet for normal back-to-backs.

## Alert rules

| Situation | Popup? |
|-----------|--------|
| Accepted/tentative meeting after **>5 minutes** free | Yes |
| New meeting **overlaps** another real meeting you’re in | Yes (“switch?”) |
| Calendar **solo work block** (only you on the invite, or Focus Time) before a real meeting | Block ignored for timing — real meeting still gets a popup |
| Back-to-back after another **real** meeting (≤5 min gap, no overlap) | No |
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
./install.sh
python3 check_meeting_gap.py --force-popup   # optional test
```

(Use the clone URL from this repository’s green **Code** button.)

Full walkthrough (Homebrew, `gws` auth, troubleshooting): **[INSTALL.md](INSTALL.md)**.

## Useful commands

```bash
python3 check_meeting_gap.py --list          # today’s blockers + alertable meetings
python3 check_meeting_gap.py --force-popup   # test the dialog
python3 check_meeting_gap.py --dry-run --now "2026-12-02T14:00:10"
./uninstall.sh                               # remove the LaunchAgent
launchctl list | grep meeting-gap            # confirm agent is loaded
```

## How it runs

`install.sh` registers a per-user LaunchAgent (`com.meeting-gap-alert`) that runs `check_meeting_gap.py` on a 5-minute clock. State and logs stay local (`state.json`, `check.log`) and are gitignored.

## Privacy

- Calendar access is **read-only** when you use `gws auth login -s calendar --readonly`
- Credentials live in your machine’s `gws` config / keyring — nothing is sent to a third-party server by this project
- Each person installs and authenticates as themselves

## License

MIT — see [LICENSE](LICENSE).
