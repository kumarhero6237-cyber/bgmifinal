#!/usr/bin/env python3
"""
BGMI ID Info API – Dynamic Region Detection
Fetches username from rooter.gg, region from player profile.
"""

import requests
import json
import time
import re
import os
from urllib.parse import unquote
from flask import Flask, request, jsonify
from bs4 import BeautifulSoup

app = Flask(__name__)

# ---------- Config ----------
CACHE_TTL = 300
USER_CACHE = {}
TOKEN_CACHE = {"token": None, "expires_at": 0}

# ---------- Token (rooter.gg) ----------
def get_authorization_token(session, force_refresh=False):
    global TOKEN_CACHE
    now = time.time()
    if not force_refresh and TOKEN_CACHE["token"] and TOKEN_CACHE["expires_at"] > now:
        return TOKEN_CACHE["token"]

    try:
        url = "https://www.rooter.gg/"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        }
        resp = session.get(url, headers=headers, timeout=10)
        user_auth = session.cookies.get("user_auth")
        if not user_auth:
            return None
        token_data = json.loads(unquote(user_auth))
        token = token_data.get("accessToken")
        if token:
            TOKEN_CACHE["token"] = token
            TOKEN_CACHE["expires_at"] = now + 3600
        return token
    except Exception as e:
        print(f"Token fetch error: {e}")
        return None

# ---------- Fetch Username (rooter.gg) ----------
def fetch_username(uid):
    session = requests.Session()
    token = get_authorization_token(session)
    if not token:
        return None
    url = f"https://bazaar.rooter.io/order/getUnipinUsername?gameCode=BGMI_IN&id={uid}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Device-Type": "web",
        "App-Version": "1.0.0",
        "Device-Id": "api-service",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json",
        "Referer": "https://www.rooter.gg/"
    }
    try:
        resp = session.get(url, headers=headers, timeout=15)
        data = resp.json()
        if data.get("transaction") == "SUCCESS":
            return data.get("unipinRes", {}).get("username")
    except Exception as e:
        print(f"Username fetch error for {uid}: {e}")
    return None

# ---------- Fetch Region from Player Profile ----------
def fetch_region(uid):
    """Scrape bgmionline.in to get player's country/region."""
    try:
        url = f"https://bgmionline.in/player/{uid}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        resp = requests.get(url, headers=headers, timeout=10)
        if resp.status_code != 200:
            return None
        soup = BeautifulSoup(resp.text, 'html.parser')
        
        # Look for flag image alt text
        flag = soup.find("img", src=re.compile(r'flag|country', re.I))
        if flag and flag.get("alt"):
            return flag["alt"].strip()
        
        # Look for text containing "Country" or "Region"
        for elem in soup.find_all(text=True):
            txt = elem.strip()
            if txt and ("country" in txt.lower() or "region" in txt.lower()):
                parent = elem.parent
                if parent:
                    full = parent.get_text(strip=True)
                    match = re.search(r'[Cc]ountry\s*[:.]?\s*([A-Za-z\s]+)', full)
                    if match:
                        return match.group(1).strip()
        return None
    except Exception as e:
        print(f"Region fetch error for {uid}: {e}")
        return None

# ---------- Get Player Info ----------
def get_player_info(uid):
    now = time.time()
    if uid in USER_CACHE and now - USER_CACHE[uid]["timestamp"] < CACHE_TTL:
        return USER_CACHE[uid]["data"]

    username = fetch_username(uid)
    region = fetch_region(uid) or "India"

    result = {
        "success": True,
        "username": username or "Unknown",
        "uid": uid,
        "server": "BGMI",
        "region": region
    }
    USER_CACHE[uid] = {"data": result, "timestamp": now}
    return result

# ---------- Routes ----------
@app.route('/')
def home():
    return jsonify({
        "service": "BGMI ID Info API",
        "endpoint": "/api/bgmi?uid=<UID>",
        "example": "/api/bgmi?uid=5120321397"
    })

@app.route('/api/bgmi', methods=['GET'])
def bgmi_info():
    uid = request.args.get('uid')
    if not uid:
        return jsonify({"success": False, "error": "Missing 'uid' parameter"}), 400
    if not uid.isdigit():
        return jsonify({"success": False, "error": "UID must be numeric"}), 400

    data = get_player_info(uid)
    return jsonify(data), 200

# ---------- Local Development ----------
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5050))
    app.run(host="0.0.0.0", port=port, debug=False)
