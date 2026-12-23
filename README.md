# FunWild – YouTube Shorts Automation

Automated publishing of six separate Shorts every day to the configured YouTube channel.

## Daily publishing plan (India time)

| Time (IST) | Video |
|---|---|
| 08:00 | Funny cartoon Short |
| 10:00 | Nature Short |
| 13:00 | Funny cartoon Short |
| 15:00 | Nature Short |
| 17:00 | Funny cartoon Short |
| 19:00 | Nature Short |

Each run creates and uploads one Short. Funny and nature content alternate throughout the day.

## Workflow

GitHub Actions schedules runs at 02:30, 04:30, 07:30, 09:30, 11:30, and 13:30 UTC, corresponding to the six India-time slots above. Manual `workflow_dispatch` is enabled, but the script only publishes when run during a configured IST hour.

## Required GitHub Actions secrets

Open **Settings → Secrets and variables → Actions → New repository secret** and add:

| Secret name | Value |
|---|---|
| `GOOGLE_CLIENT_ID` | OAuth client ID |
| `GOOGLE_CLIENT_SECRET` | OAuth client secret |
| `GOOGLE_REFRESH_TOKEN` | Refresh token authorized with both `https://www.googleapis.com/auth/youtube.upload` and `https://www.googleapis.com/auth/youtube.readonly` |

Never put these values in source files, commits, README, or chat.

## Channel safety check

The workflow targets channel ID `UCXg85Tkaa2FpTIKQcxDm2Cw`. Before uploading, the script verifies that the Google OAuth account can access that exact channel. If it cannot, the run stops instead of uploading to a different channel.

Changing a channel's display name or handle does not change its Channel ID.

## Editing and content notes

- Videos are rendered in vertical 1080×1920 format with Hindi narration and captions.
- Nature footage is sourced from Wikimedia Commons; attribution and license information are included in the description.
- The funny video is a simple locally generated 2D animation using Pillow and FFmpeg. It is not a cinematic generative-AI cartoon.
- Free services such as gTTS and Wikimedia Commons may occasionally fail or rate-limit a run.
- Upload visibility remains **Public**.
- The YouTube channel display name itself is not changed by this repository workflow.
