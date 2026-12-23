# YouTube Shorts Automation

Automation for the YouTube channel configured by `YOUTUBE_CHANNEL_ID`.

## What each run creates

- One Hindi nature/wildlife facts Short using Wikimedia Commons footage, Hindi gTTS narration and captions.
- One original simple 2D cartoon comedy Short, drawn locally with Pillow and rendered with FFmpeg. This is basic 2D animation, not cinematic AI-generated animation.
- Both videos are uploaded as **Public**.

## Schedule

GitHub Actions runs at **08:00, 14:00 and 20:00 India time** every day. That is six Shorts daily: three nature and three cartoon. Manual workflow dispatch is also available.

## Required GitHub Actions secrets

Open **Settings → Secrets and variables → Actions → New repository secret** and add:

| Secret name | Value |
|---|---|
| `GOOGLE_CLIENT_ID` | OAuth client ID |
| `GOOGLE_CLIENT_SECRET` | OAuth client secret |
| `GOOGLE_REFRESH_TOKEN` | Refresh token authorized with both `https://www.googleapis.com/auth/youtube.upload` and `https://www.googleapis.com/auth/youtube.readonly` |

Never put these values in source files, commits, README, or chat.

## Channel safety check

The workflow currently targets channel ID `UCXg85Tkaa2FpTIKQcxDm2Cw`. Before uploading, the script checks that the Google OAuth account can access that exact channel. If the OAuth account cannot access it, the run stops instead of uploading to another channel.

Changing a channel's display name or handle does not change its Channel ID. The ID is the stable channel identifier.

## Important

- Upload visibility is **Public**.
- The Google OAuth account must own or manage the target YouTube channel and have upload permission.
- If the existing refresh token was created without the read-only scope, re-authorize the correct Google account with both scopes above and replace the `GOOGLE_REFRESH_TOKEN` secret.
- Nature footage is sourced from Wikimedia Commons; attribution and license information are included in the description.
- The cartoon is a simple locally generated 2D animation with Hindi TTS. It is not a high-end AI cartoon video.
- Free services such as gTTS and Commons may occasionally fail or rate-limit a run.
