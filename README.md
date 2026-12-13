# Nucleus campaign alert → WhatsApp

Sends you a WhatsApp message when [Nucleus](https://nucleus.codes/opportunities/) lists a new campaign or when a listed campaign opens.

It checks Nucleus's public campaign list every 5 minutes on GitHub Actions, so it keeps running when your computer is off.

## What the alert looks like

```
🚨 NEW Nucleus campaign

*Handles Link*
Type: Contribution
Reward type: Stablecoins
Reward: $7,000
Paid places: Top 200
Status: OPEN
Opens: 08 Dec 2026, 14:00 UTC
Closes: 05 Jan 2027, 14:00 UTC
⏱ Opened 6 min ago

https://nucleus.codes/opportunities/handleslink/
```

## Setup

1. **Get your CallMeBot key (on your phone)**
   - Save **+34 621 34 34 03** in your contacts (any name).
   - On WhatsApp, send it: `I allow callmebot to send me messages`
   - It replies with your API key. If no reply comes within 2 minutes, try again after 24 hours.
   - The free service is for personal use and only messages your own number.

2. **Add two secrets to the GitHub repo**
   Go to Settings → Secrets and variables → Actions → New repository secret, or run these in Terminal (each one asks you to paste the value):
   ```bash
   gh secret set CALLMEBOT_PHONE      # your WhatsApp number with country code, e.g. +234...
   gh secret set CALLMEBOT_APIKEY     # the key CallMeBot sent you
   ```

3. **Send yourself a test message**
   Actions tab → "Check Nucleus campaigns" → Run workflow → tick "Send a test WhatsApp message" → Run.

From then on it runs by itself.

## Notes
- `state.json` stores the campaigns that have already been seen, so you only hear about new ones.
- GitHub sometimes runs scheduled jobs a few minutes late, so expect alerts within about 5–15 minutes.
- To run it on your own computer instead, copy `.env.example` to `.env`, fill it in, and run `python3 nucleus_alert.py --loop 120`.
