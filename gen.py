#!/usr/bin/env python3
"""Generate mihomo config: VLESS-WS inbound -> VPNGate residential pool fallback.
Pool is refreshed at container start from the public VPN Gate directory mirror,
screened with ip-api (hosting=false, proxy=false, country match).
Fail-closed: if no residential node passes, outbound is REJECT (never DIRECT)."""
import base64, csv, io, json, os, re, sys, urllib.request

MIRRORS = [
    "https://cdn.jsdelivr.net/gh/GeorgeXie2333/vpngate-list-mirror@latest/data/vpngate.csv",
    "https://www.vpngate.net/api/iphone/",
]
COUNTRIES = {"JP": "日本家宽", "KR": "韩国家宽", "TH": "泰国家宽", "VN": "越南家宽"}
PER_COUNTRY = 4
UUID = os.environ.get("UUID", "")
if not UUID:
    print("UUID env required", file=sys.stderr); sys.exit(1)

def fetch(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")

rows = None
for url in MIRRORS:
    try:
        text = fetch(url)
        lines = [l for l in text.splitlines() if l and not l.startswith("*")]
        lines[0] = lines[0].lstrip("#")
        rows = list(csv.DictReader(io.StringIO("\n".join(lines))))
        if rows:
            print(f"pool source {url}: {len(rows)} rows"); break
    except Exception as e:
        print(f"fetch failed {url}: {e}", file=sys.stderr)
if not rows:
    print("no pool source reachable", file=sys.stderr); sys.exit(1)

cands = [r for r in rows
         if r["CountryShort"] in COUNTRIES
         and not r["HostName"].startswith("public-vpn")]
for r in cands:
    try: r["Score"] = int(r["Score"])
    except Exception: r["Score"] = 0
cands.sort(key=lambda r: -r["Score"])
cands = cands[:90]

# ip-api batch screening
info = {}
try:
    body = json.dumps([{"query": r["IP"],
                        "fields": "status,countryCode,city,isp,proxy,hosting,query"}
                       for r in cands]).encode()
    req = urllib.request.Request("http://ip-api.com/batch", data=body,
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        for x in json.loads(resp.read().decode()):
            if x.get("status") == "success":
                info[x["query"]] = x
except Exception as e:
    print(f"ip-api failed: {e}", file=sys.stderr)

clean = []
for r in cands:
    a = info.get(r["IP"], {})
    if a.get("hosting") is False and a.get("proxy") is False \
            and a.get("countryCode") == r["CountryShort"]:
        r["_api"] = a
        clean.append(r)
print(f"clean residential candidates: {len(clean)}")

sel = []
for cc in COUNTRIES:
    sel += [r for r in clean if r["CountryShort"] == cc][:PER_COUNTRY]

def block(tag, text):
    m = re.search(rf"<{tag}>\s*(.*?)\s*</{tag}>", text, re.S)
    return m.group(1).strip() if m else ""

def yb(s, indent):
    return "\n".join(" " * indent + l for l in s.splitlines())

out = ["mixed-port: 17890", "allow-lan: false", "mode: rule", "log-level: warning",
       "listeners:",
       "  - name: vless-in", "    type: vless", "    port: 18080",
       "    listen: 127.0.0.1", "    ws-path: /ws", "    users:",
       f"      - username: home", f"        uuid: {UUID}",
       "proxies:"]
by = {}
for i, r in enumerate(sel):
    try:
        ovpn = base64.b64decode(r["OpenVPN_ConfigData_Base64"]).decode("utf-8", "ignore")
    except Exception:
        continue
    remote = re.search(r"^remote\s+(\S+)\s+(\d+)", ovpn, re.M)
    if not remote:
        continue
    proto = re.search(r"^proto\s+(\S+)", ovpn, re.M)
    cipher = re.search(r"^cipher\s+(\S+)", ovpn, re.M)
    auth = re.search(r"^auth\s+(\S+)", ovpn, re.M)
    name = f"{COUNTRIES[r['CountryShort']]}-{i}"
    by.setdefault(r["CountryShort"], []).append(name)
    out += [f'  - name: "{name}"', "    type: openvpn",
            f"    server: {remote.group(1)}", f"    port: {remote.group(2)}",
            f"    proto: {proto.group(1) if proto else 'tcp'}",
            "    username: vpn", "    password: vpn"]
    if cipher: out.append(f"    cipher: {cipher.group(1)}")
    if auth: out.append(f"    auth: {auth.group(1)}")
    for tag in ("ca", "cert", "key"):
        b = block(tag, ovpn)
        if b:
            out.append(f"    {tag}: |"); out.append(yb(b, 6))
    out.append("    udp: true")

out.append("proxy-groups:")
out += ["  - name: 家宽出口", "    type: select", "    proxies:"]
for cc in by:
    out.append(f"      - {COUNTRIES[cc]}")
if not by:
    out.append("      - REJECT")
for cc, names in by.items():
    out += [f"  - name: {COUNTRIES[cc]}", "    type: fallback",
            "    url: https://www.gstatic.com/generate_204", "    interval: 180",
            "    proxies:"]
    for n in names:
        out.append(f'      - "{n}"')
out += ["rules:", "  - MATCH,家宽出口"]

with open("config.yaml", "w") as f:
    f.write("\n".join(out) + "\n")
summary = {COUNTRIES[cc]: len(ns) for cc, ns in by.items()}
print("selected:", json.dumps(summary, ensure_ascii=False))
with open("pool-summary.json", "w") as f:
    json.dump(summary, f, ensure_ascii=False)
