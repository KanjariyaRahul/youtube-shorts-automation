# FunWild – YouTube Shorts Automation

Automated daily publishing of two separate Shorts to the configured YouTube channel.

## Daily publishing plan (India time)

- **08:00 IST — Nature Short:** Hindi narration, portrait nature footage, burned-in captions, and source/license attribution in the description.
- **20:00 IST — Funny Short:** original simple 2D cartoon comedy, Hindi narration, on-screen captions, and comedy metadata.

This is **2 Shorts per day** (one nature + one funny), not two Shorts at every workflow run.

## Workflow

GitHub Actions runs at 02:30 UTC (08:00 IST) and 14:30 UTC (20:00 IST). Manual `workflow_dispatch` is enabled. The script selects the video type based on the scheduled slot.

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
