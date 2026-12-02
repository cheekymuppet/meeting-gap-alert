#!/bin/zsh
# Install the meeting-gap popup LaunchAgent for the current Mac user.
# Usage: ./install.sh [--mode gaps|all]
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
LABEL="com.meeting-gap-alert"
PLIST_DST="$HOME/Library/LaunchAgents/$LABEL.plist"
MODE="gaps"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --mode)
      MODE="${2:-}"
      shift 2
      ;;
    --mode=*)
      MODE="${1#--mode=}"
      shift
      ;;
    *)
      echo "Usage: $0 [--mode gaps|all]" >&2
      exit 1
      ;;
  esac
done

if [[ "$MODE" != "gaps" && "$MODE" != "all" ]]; then
  echo "ERROR: --mode must be 'gaps' or 'all' (got: $MODE)" >&2
  exit 1
fi

chmod +x "$DIR/check_meeting_gap.py" "$DIR/install.sh" "$DIR/uninstall.sh" 2>/dev/null || true

# Prefer Homebrew Python when present; otherwise whatever `python3` is.
if [[ -x /opt/homebrew/bin/python3 ]]; then
  PYTHON=/opt/homebrew/bin/python3
elif [[ -x /usr/local/bin/python3 ]]; then
  PYTHON=/usr/local/bin/python3
else
  PYTHON="$(command -v python3)"
fi

if [[ -z "${PYTHON}" ]]; then
  echo "ERROR: python3 not found. Install Python 3 (e.g. via Homebrew) and retry." >&2
  exit 1
fi

if ! command -v gws >/dev/null 2>&1 && [[ ! -x /opt/homebrew/bin/gws ]] && [[ ! -x /usr/local/bin/gws ]]; then
  echo "ERROR: gws (Google Workspace CLI) not found." >&2
  echo "Follow INSTALL.md steps 3–5 (Homebrew + brew install googleworkspace-cli + auth)," >&2
  echo "then re-run ./install.sh. Cursor is not required." >&2
  exit 1
fi

echo "Using Python: $PYTHON"
echo "Setting mode=$MODE"
"$PYTHON" "$DIR/check_meeting_gap.py" --set-mode "$MODE"
echo "Checking calendar access..."
"$PYTHON" "$DIR/check_meeting_gap.py" --list

# Generate a per-user plist (paths differ per laptop)
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST_DST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
	<key>Label</key>
	<string>${LABEL}</string>
	<key>ProgramArguments</key>
	<array>
		<string>${PYTHON}</string>
		<string>${DIR}/check_meeting_gap.py</string>
	</array>
	<key>StartCalendarInterval</key>
	<array>
		<dict><key>Minute</key><integer>0</integer></dict>
		<dict><key>Minute</key><integer>5</integer></dict>
		<dict><key>Minute</key><integer>10</integer></dict>
		<dict><key>Minute</key><integer>15</integer></dict>
		<dict><key>Minute</key><integer>20</integer></dict>
		<dict><key>Minute</key><integer>25</integer></dict>
		<dict><key>Minute</key><integer>30</integer></dict>
		<dict><key>Minute</key><integer>35</integer></dict>
		<dict><key>Minute</key><integer>40</integer></dict>
		<dict><key>Minute</key><integer>45</integer></dict>
		<dict><key>Minute</key><integer>50</integer></dict>
		<dict><key>Minute</key><integer>55</integer></dict>
	</array>
	<key>RunAtLoad</key>
	<true/>
	<key>WorkingDirectory</key>
	<string>${DIR}</string>
	<key>StandardOutPath</key>
	<string>${DIR}/launchd.out.log</string>
	<key>StandardErrorPath</key>
	<string>${DIR}/launchd.err.log</string>
	<key>EnvironmentVariables</key>
	<dict>
		<key>PATH</key>
		<string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string>
		<key>HOME</key>
		<string>${HOME}</string>
	</dict>
</dict>
</plist>
EOF

UID_NUM="$(id -u)"

# Reload this agent
launchctl bootout "gui/${UID_NUM}/${LABEL}" 2>/dev/null || true
launchctl unload "$PLIST_DST" 2>/dev/null || true

if launchctl bootstrap "gui/${UID_NUM}" "$PLIST_DST" 2>/dev/null; then
  launchctl enable "gui/${UID_NUM}/${LABEL}" 2>/dev/null || true
  launchctl kickstart -k "gui/${UID_NUM}/${LABEL}" 2>/dev/null || true
else
  launchctl load "$PLIST_DST"
fi

echo
echo "Installed (mode=$MODE). Checks Google Calendar every 5 minutes (:00, :05, … :55)."
echo "Status:"
launchctl list | grep meeting-gap || true
echo
echo "Switch mode later without reinstalling:"
echo "  $PYTHON $DIR/check_meeting_gap.py --set-mode gaps   # free-time / overlap only"
echo "  $PYTHON $DIR/check_meeting_gap.py --set-mode all    # every non-blocker meeting"
echo
echo "Test popup:"
echo "  $PYTHON $DIR/check_meeting_gap.py --force-popup"
echo
echo "Uninstall:"
echo "  $DIR/uninstall.sh"
