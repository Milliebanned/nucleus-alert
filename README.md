# Nucleus campaign alert → WhatsApp

Sends you a WhatsApp message when [Nucleus](https://nucleus.codes/opportunities/) lists a new campaign or when a listed campaign opens.

It checks Nucleus's public campaign list every 5 minutes on GitHub Actions, so it keeps running when your computer is off. Messages are sent through [Green-API](https://green-api.com) from a **second** WhatsApp number to your **main** number.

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

1. **Create a free Green-API account** at https://console.green-api.com and create an instance on the free **Developer** plan.
2. **Link your second WhatsApp number** to the instance: open the instance, show the QR code, then on the phone with the second number open WhatsApp → Settings → Linked devices → Link a device, and scan it. Wait until the instance says it is authorized.
3. **Copy three values from the instance page:** `apiUrl`, `idInstance` and `apiTokenInstance`.
4. **Add four secrets to this repo.** Run each line in Terminal and paste the value when asked:
   ```bash
   gh secret set GREENAPI_URL --repo Milliebanned/nucleus-alert          # the apiUrl
   gh secret set GREENAPI_ID_INSTANCE --repo Milliebanned/nucleus-alert  # the idInstance
   gh secret set GREENAPI_API_TOKEN --repo Milliebanned/nucleus-alert    # the apiTokenInstance
   gh secret set GREENAPI_TO --repo Milliebanned/nucleus-alert           # your MAIN number, e.g. +234...
   ```
5. **Send a test message:** Actions tab → "Check Nucleus campaigns" → Run workflow → tick "Send a test WhatsApp message" → Run.

## Notes
- `state.json` stores the campaigns already seen, so you only hear about new ones. A campaign whose alert fails to send is retried on the next run.
- GitHub sometimes runs scheduled jobs a few minutes late, so expect alerts within about 5–15 minutes.
- The free Developer plan allows messaging up to 3 chats a month; this only uses one (your main number).
- Green-API is unofficial, so keep the second number for this only.
- CallMeBot and Twilio are still supported: set `WHATSAPP_PROVIDER` and see `.env.example`.
- To run it on your own computer instead, copy `.env.example` to `.env`, fill it in, and run `python3 nucleus_alert.py --loop 120`.
