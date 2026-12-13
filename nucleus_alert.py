#!/usr/bin/env python3
"""
Nucleus campaign alert -> WhatsApp.

Checks the public Nucleus campaign list (api.nucleus.codes) and sends a
WhatsApp message when:
  * a campaign appears that has never been seen before, or
  * a campaign that was already listed switches to OPEN.

Standard library only. Settings come from environment variables or a
.env file next to this script (see .env.example).

Usage:
  python3 nucleus_alert.py              # check once (for cron / GitHub Actions)
  python3 nucleus_alert.py --loop 120   # keep checking every 120 seconds
  python3 nucleus_alert.py --test       # send a test WhatsApp message
  python3 nucleus_alert.py --dry-run    # print alerts instead of sending
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
API_URL = (
    "https://api.nucleus.codes/v1/projects/?skip=0&limit=100"
    "&fields=id,slug,name,status,start_time,end_time,additional_fields,is_private"
)
CAMPAIGN_URL = "https://nucleus.codes/opportunities/{slug}/"
USER_AGENT = "Mozilla/5.0 (compatible; campaign-alert/1.0)"


# ---------------------------------------------------------------- settings
def load_env_file(path):
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def setting(name, default=""):
    return os.environ.get(name, default).strip()


# ---------------------------------------------------------------- fetching
def http_get(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8")


def fetch_campaigns():
    data = json.loads(http_get(API_URL))
    projects = data.get("projects") or []
    return [p for p in projects if p.get("id") and not p.get("is_private")]


# ---------------------------------------------------------------- state
def load_state(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_state(path, state):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, sort_keys=True)
    os.replace(tmp, path)


# ---------------------------------------------------------------- message
def parse_utc(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def fmt_time(dt):
    return dt.strftime("%d %b %Y, %H:%M UTC") if dt else "?"


def describe_age(start, now):
    if not start:
        return ""
    minutes = int((now - start).total_seconds() // 60)
    if minutes < 0:
        hours, mins = divmod(-minutes, 60)
        return f"Opens in {hours}h {mins}m"
    if minutes < 60:
        return f"Opened {minutes} min ago"
    hours, mins = divmod(minutes, 60)
    if hours < 48:
        return f"Opened {hours}h {mins}m ago"
    return f"Opened {hours // 24} days ago"


def build_message(p, reason, now):
    fields = p.get("additional_fields") or {}
    start = parse_utc(p.get("start_time"))
    end = parse_utc(p.get("end_time"))
    title = "NEW Nucleus campaign" if reason == "new" else "Nucleus campaign is now OPEN"

    lines = [f"🚨 {title}", "", f"*{p.get('name', '?')}*"]
    labels = [
        ("campaign_type", "Type"),
        ("reward_type", "Reward type"),
        ("reward_amount", "Reward"),
        ("total_reward_amount", "Total reward"),
        ("contribution_reward", "Contribution reward"),
        ("reputation_reward", "Reputation reward"),
        ("eligibility", "Paid places"),
        ("contribution_eligibility", "Contribution places"),
        ("reputation_eligibility", "Reputation places"),
    ]
    for key, label in labels:
        if fields.get(key):
            lines.append(f"{label}: {fields[key]}")
    lines.append(f"Status: {p.get('status', '?')}")
    lines.append(f"Opens: {fmt_time(start)}")
    lines.append(f"Closes: {fmt_time(end)}")
    age = describe_age(start, now)
    if age:
        lines.append(f"⏱ {age}")
    lines += ["", CAMPAIGN_URL.format(slug=p.get("slug", ""))]
    return "\n".join(lines)


# ---------------------------------------------------------------- sending
def send_callmebot(text):
    phone = setting("CALLMEBOT_PHONE")
    apikey = setting("CALLMEBOT_APIKEY")
    if not phone or not apikey:
        raise RuntimeError("Set CALLMEBOT_PHONE and CALLMEBOT_APIKEY")
    query = urllib.parse.urlencode({"phone": phone, "text": text, "apikey": apikey})
    body = http_get("https://api.callmebot.com/whatsapp.php?" + query)
    if "error" in body.lower() and "queued" not in body.lower():
        raise RuntimeError("CallMeBot said: " + body[:300])


def send_twilio(text):
    sid = setting("TWILIO_ACCOUNT_SID")
    token = setting("TWILIO_AUTH_TOKEN")
    sender = setting("TWILIO_WHATSAPP_FROM")  # e.g. whatsapp:+14155238886
    to = setting("TWILIO_WHATSAPP_TO")        # e.g. whatsapp:+2348000000000
    if not all([sid, token, sender, to]):
        raise RuntimeError("Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_WHATSAPP_FROM, TWILIO_WHATSAPP_TO")
    url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
    data = urllib.parse.urlencode({"From": sender, "To": to, "Body": text}).encode()
    req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT})
    import base64
    auth = base64.b64encode(f"{sid}:{token}".encode()).decode()
    req.add_header("Authorization", "Basic " + auth)
    with urllib.request.urlopen(req, timeout=30) as resp:
        if resp.status >= 300:
            raise RuntimeError(f"Twilio HTTP {resp.status}")


def send_greenapi(text):
    """Green-API: sends from a second WhatsApp number you linked by QR code."""
    api_url = (setting("GREENAPI_URL") or "https://api.green-api.com").rstrip("/")
    instance = setting("GREENAPI_ID_INSTANCE")
    token = setting("GREENAPI_API_TOKEN")
    to = "".join(ch for ch in setting("GREENAPI_TO") if ch.isdigit())  # your main number
    if not all([instance, token, to]):
        raise RuntimeError("Set GREENAPI_ID_INSTANCE, GREENAPI_API_TOKEN and GREENAPI_TO")
    url = f"{api_url}/waInstance{instance}/sendMessage/{token}"
    body = json.dumps({"chatId": f"{to}@c.us", "message": text}).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers={
        "User-Agent": USER_AGENT, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            reply = json.loads(resp.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"Green-API HTTP {exc.code}: {detail}") from None
    if not reply.get("idMessage"):
        raise RuntimeError(f"Green-API did not accept the message: {reply}")


def send(text, dry_run=False):
    provider = setting("WHATSAPP_PROVIDER", "greenapi").lower()
    if dry_run or provider == "print":
        print("----- message -----\n" + text + "\n-------------------")
        return
    if provider == "greenapi":
        send_greenapi(text)
    elif provider == "callmebot":
        send_callmebot(text)
    elif provider == "twilio":
        send_twilio(text)
    else:
        raise RuntimeError(f"Unknown WHATSAPP_PROVIDER: {provider}")
    print("Sent WhatsApp message via " + provider)


# ---------------------------------------------------------------- main loop
def check_once(state_path, dry_run=False, announce_existing=False):
    now = datetime.now(timezone.utc)
    campaigns = fetch_campaigns()
    state = load_state(state_path)
    first_run = state is None
    state = state or {"seen": {}}
    seen = state["seen"]

    alerts = []
    for p in campaigns:
        pid, status = p["id"], str(p.get("status"))
        before = seen.get(pid)
        if before is None:
            if not first_run or (announce_existing and status == "OPEN"):
                alerts.append((p, "new"))
        elif before.get("status") != "OPEN" and status == "OPEN":
            alerts.append((p, "opened"))
        seen[pid] = {"slug": p.get("slug"), "name": p.get("name"), "status": status}

    # Send oldest first so the newest ends up at the bottom of the chat.
    alerts.sort(key=lambda a: a[0].get("start_time") or "")
    failures = 0
    for p, reason in alerts:
        try:
            send(build_message(p, reason, now), dry_run=dry_run)
        except Exception as exc:  # keep going; retry next run
            failures += 1
            seen.pop(p["id"], None)
            print(f"Failed to send alert for {p.get('slug')}: {exc}", file=sys.stderr)
        time.sleep(2)

    state["last_check"] = now.isoformat()
    save_state(state_path, state)
    if first_run:
        print(f"First run: remembered {len(campaigns)} existing campaigns. "
              "You'll be alerted about new ones from now on.")
    print(f"{now:%Y-%m-%d %H:%M:%S} UTC  checked {len(campaigns)} campaigns, "
          f"{len(alerts) - failures} alert(s) sent, {failures} failed")
    return failures == 0


def main():
    load_env_file(os.path.join(HERE, ".env"))
    ap = argparse.ArgumentParser(description="Nucleus campaign -> WhatsApp alerts")
    ap.add_argument("--loop", type=int, metavar="SECONDS", help="keep checking every N seconds")
    ap.add_argument("--test", action="store_true", help="send a test WhatsApp message and exit")
    ap.add_argument("--dry-run", action="store_true", help="print alerts instead of sending")
    ap.add_argument("--announce-existing", action="store_true",
                    help="on the very first run, also alert about campaigns already open")
    ap.add_argument("--state", default=setting("STATE_FILE") or os.path.join(HERE, "state.json"))
    args = ap.parse_args()

    if args.test:
        send("✅ Nucleus alert is connected. You'll get a WhatsApp message here "
             "when Nucleus launches a new campaign.", dry_run=args.dry_run)
        return

    if not args.loop:
        ok = check_once(args.state, args.dry_run, args.announce_existing)
        sys.exit(0 if ok else 1)

    while True:
        try:
            check_once(args.state, args.dry_run, args.announce_existing)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            print(f"Check failed, will retry: {exc}", file=sys.stderr)
        time.sleep(max(30, args.loop))


if __name__ == "__main__":
    main()
