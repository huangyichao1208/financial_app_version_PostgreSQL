# Daily market collection on Linux

The user timer runs daily at 10:00 America/Vancouver. It starts the Python
collector directly, even when Flask is stopped. A missed timer run is triggered
when the timer becomes active again. Each run checks 14 calendar days,
skips weekends and fills each indicator separately. The window ends today
from 16:00 Shanghai time and yesterday before then.
Empty responses leave gaps, including on holidays. Failed or incomplete requests
leave existing rows intact. Check the journal for individual dates.

## Install

Set the collector’s `DATABASE_URL` to the same initialized PostgreSQL database
as Flask. In the installed service, add an `EnvironmentFile=` entry under
`[Service]` pointing to a private local file containing `DATABASE_URL=...`.
From the project root, with uv and systemd available, run

```sh
uv sync --locked
units="$HOME/.config/systemd/user"
mkdir -p "$units"
install -m 0644 deploy/collect_sentiment.service deploy/collect_sentiment.timer "$units/"
```

The service assumes the project lives in `$HOME/financial_app_version1`.
If it lives elsewhere, edit both `WorkingDirectory` and the Python path in
`ExecStart` in the installed service before continuing. In a user unit, `%h`
stands for your home directory.

## Verify and start

```sh
systemctl --user daemon-reload
systemd-analyze --user verify "$units/collect_sentiment.service" "$units/collect_sentiment.timer"
systemd-analyze calendar '*-*-* 10:00:00 America/Vancouver'
systemctl --user start collect_sentiment.service
journalctl --user -u collect_sentiment.service -n 50 --no-pager
```

The manual run writes real history. Open both Market Sentiment pages to check
the saved dates. Enable the timer and check the next run with

```sh
systemctl --user enable --now collect_sentiment.timer
systemctl --user list-timers --all collect_sentiment.timer
```

For unattended operation while logged out, enable lingering for this account
if needed with `sudo loginctl enable-linger "$USER"`. This keeps the user's
systemd manager running after logout.

To stop scheduling, run `systemctl --user disable --now collect_sentiment.timer`.
This keeps saved data and manual Refresh available.
