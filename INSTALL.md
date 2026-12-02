# Install guide (no Cursor needed)

This Mac helper checks **your** Google Calendar every 5 minutes and can pop up a dialog (with a sound) when a meeting starts.

**Default mode (`gaps`):** alert if you had **more than 5 minutes free** before it, or if it **overlaps** another real meeting.

**All-meetings mode (`all`):** alert for every real meeting (still skips work blockers).

**Work blockers** are events **you organise** (you are the owner), with nobody else listed — or Focus Time. Invites from someone else are never blockers, even when the guest list is hidden.

Expect **15–25 minutes** the first time (mostly Google sign-in).

---

## 1. Get the project

```bash
git clone https://github.com/<owner>/meeting-gap-alert.git
cd meeting-gap-alert
```

(Use the clone URL from this repository’s green **Code** button.)

Or download the ZIP from GitHub (**Code → Download ZIP**), unzip it, and put the folder somewhere **permanent**, for example `~/Tools/meeting-gap-alert`.

Don’t leave it only in Downloads if you empty that folder often — the background job points at this path.

---

## 2. Open Terminal

Press `Cmd + Space`, type **Terminal**, press Enter, then:

```bash
cd ~/Tools/meeting-gap-alert   # or your clone path
```

---

## 3. Install Homebrew (skip if you already have it)

```bash
brew --version
```

If missing:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

On Apple Silicon, run the `brew shellenv` lines the installer prints (typically):

```bash
echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
eval "$(/opt/homebrew/bin/brew shellenv)"
```

---

## 4. Install `gws` (Google Workspace CLI)

```bash
brew install googleworkspace-cli
gws --version
```

---

## 5. Connect `gws` to Google Calendar

You only need **Calendar** read access. Pick one path.

### Path A — team shared OAuth client

If a teammate gives you `client_secret.json`:

```bash
mkdir -p ~/.config/gws
cp /path/to/client_secret.json ~/.config/gws/client_secret.json
gws auth login -s calendar --readonly
```

Use your **work** Google account. If Google says the app isn’t verified, click **Continue**.

### Path B — self-setup with `gcloud`

```bash
brew install --cask google-cloud-sdk
gcloud auth login
gws auth setup --login
```

Prefer calendar-only scopes. If a broad scope set fails:

```bash
gws auth login -s calendar --readonly
```

### Path C — Google Cloud Console (no `gcloud`)

1. Create/pick a project in [Google Cloud Console](https://console.cloud.google.com/)
2. Enable **Google Calendar API**
3. Configure **OAuth consent screen** (External / testing is fine)
4. Add **your** work email under **Test users**
5. Create **OAuth client ID** → type **Desktop app** → download JSON
6. Save it:

```bash
mkdir -p ~/.config/gws
mv ~/Downloads/client_secret_*.json ~/.config/gws/client_secret.json
gws auth login -s calendar --readonly
```

### Prove Calendar works

```bash
gws calendar +agenda --today --format table
```

---

## 6. Install the popup agent

```bash
chmod +x install.sh uninstall.sh check_meeting_gap.py
./install.sh                 # mode=gaps (default)
# ./install.sh --mode all    # every non-blocker meeting
```

Switch later without reinstalling:

```bash
python3 check_meeting_gap.py --set-mode gaps
python3 check_meeting_gap.py --set-mode all
```

### Test

```bash
python3 check_meeting_gap.py --force-popup
```

---

## 7. Confirm it’s running

```bash
launchctl list | grep meeting-gap
```

You want `com.meeting-gap-alert`. Middle column `0` means the last run succeeded.

---

## Uninstall

```bash
./uninstall.sh
```

---

## Behaviour summary

| Rule | Behaviour |
|------|-----------|
| When | Near meeting **start** (within the 5‑minute check) |
| Which meetings | Timed **accepted** / **tentative** |
| Ignored | Declined, not responded, all‑day, cancelled, free/transparent |
| Work blockers | **You** are the organizer and nobody else is listed (or Focus Time) — no popup; ignored for gap/back-to-back |
| Hidden guest lists | Still a real meeting if someone else owns the event |
| Mode `gaps` | Popup if **>5 minutes** free, or overlapping another real meeting |
| Mode `all` | Popup for every non-blocker meeting |
| Back‑to‑back (`gaps`) | Quiet after a real meeting; popup if only a work blocker came before |

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `brew: command not found` | Finish Homebrew install + `brew shellenv`, new Terminal tab |
| `gws: command not found` | `brew install googleworkspace-cli`, new tab |
| Access blocked / app not verified | Add yourself as OAuth **Test user**, retry login, click **Continue** |
| Wrong path / can’t open script | `cd` into the real project folder |
| Moved the folder | Run `./install.sh` again from the new location |
| No popup for a meeting | Check RSVP; run `python3 check_meeting_gap.py --list` |

---

## Tip for distributors

Share the GitHub URL. Optionally share one Desktop OAuth `client_secret.json` from a team GCP project and add each person’s email as a Test user — Path A then takes about two minutes.
