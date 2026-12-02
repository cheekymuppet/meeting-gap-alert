#!/bin/zsh
# Stop and remove the meeting-gap popup LaunchAgent for this Mac user.
set -euo pipefail

LABEL="com.meeting-gap-alert"
UID_NUM="$(id -u)"

launchctl bootout "gui/${UID_NUM}/${LABEL}" 2>/dev/null || true
launchctl unload "$HOME/Library/LaunchAgents/${LABEL}.plist" 2>/dev/null || true
rm -f "$HOME/Library/LaunchAgents/${LABEL}.plist"

echo "Uninstalled meeting-gap-alert LaunchAgent."
launchctl list | grep meeting-gap || echo "(none running)"
