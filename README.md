# YouTube Shorts Automation

Daily workflow for **@lifeinnature_92**. It creates one Gujarati and one Hindi vertical nature/wildlife facts Short, adds a TTS voiceover and captions, then uploads both as **Public** videos.

## What it currently does

- Runs daily at **09:00 IST** through GitHub Actions (also supports manual run).
- Uses Pexels portrait stock footage.
- Creates Gujarati and Hindi narration with gTTS.
- Crops footage to 1080×1920, adds burned-in captions, and exports MP4.
- Uploads to the configured YouTube channel with Public visibility.

This first version uses a small curated evergreen topic library. It does **not** yet perform live trend discovery, generate original animated characters, or create cinematic 2D/3D animation. Stock footage availability and free-service limits can affect a run.

## Required GitHub Actions secrets

Open **Settings → Secrets and variables → Actions → New repository secret** and add:

| Secret name | Value |
|---|---|
| `GOOGLE_CLIENT_ID` | OAuth client ID for the Google account that owns/manages the YouTube channel |
| `GOOGLE_CLIENT_SECRET` | OAuth client secret |
| `GOOGLE_REFRESH_TOKEN` | Refresh token authorized with `https://www.googleapis.com/auth/youtube.upload` |
| `PEXELS_API_KEY` | Pexels API key |

Never put these values in source files, commits, README, or chat.

## Enable and test

1. Add all four secrets above.
2. Open **Actions** and enable workflows if GitHub asks.
3. Select **Daily Gujarati and Hindi Shorts** → **Run workflow** for a manual test.
4. Check the run logs. A successful run prints both YouTube video URLs.
5. The scheduled run starts daily at 09:00 India time.

## Important

- YouTube uploads are configured as **Public**. Confirm this is what you want before enabling the workflow.
- Google OAuth must belong to an account with permission to upload to the target channel.
- If the Google OAuth app is in Testing mode, refresh-token validity may be limited. If upload returns an authorization error, re-authorize the account and replace the refresh-token secret.
- Pexels and gTTS are external services; their availability, terms, and rate limits apply.
- GitHub Actions on a public repository currently provides standard hosted-runner usage without minute charges, but service policies and resource limits still apply.
