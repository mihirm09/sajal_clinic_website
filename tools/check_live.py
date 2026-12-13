"""Health check of the live site: DNS still points straight at GitHub Pages (Cloudflare records grey),
the HTTPS certificate is valid and not close to expiry, and the main addresses load or redirect correctly.

    python3 tools/check_live.py

Runs every Monday on GitHub (.github/workflows/live-check.yml); a failure makes GitHub email the repo owner.
Standard library only.
"""
from __future__ import annotations

import datetime as dt
import http.client
import ipaddress
import socket
import ssl
import sys

DOMAIN = "drsajalkamat.com"
HOSTS = (DOMAIN, "www." + DOMAIN)
MIN_DAYS = 21  # GitHub renews about 30 days before expiry; under 21 means renewal is stuck
# GitHub Pages addresses (https://docs.github.com/pages/configuring-a-custom-domain-for-your-github-pages-site)
GITHUB = [ipaddress.ip_network(n) for n in ("185.199.108.0/22", "2606:50c0:8000::/46")]

problems: list[str] = []


def check(ok: bool, good: str, bad: str) -> None:
    print(("OK    " if ok else "FAIL  ") + (good if ok else bad))
    if not ok:
        problems.append(bad)


def dns() -> None:
    for host in HOSTS:
        ips = {info[4][0] for info in socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)}
        outside = [ip for ip in ips if not any(ipaddress.ip_address(ip) in net for net in GITHUB)]
        check(bool(ips) and not outside, f"{host}: points to GitHub Pages ({len(ips)} addresses)",
              f"{host}: points to {', '.join(sorted(outside)) or 'nothing'}, not GitHub Pages. "
              "If these are Cloudflare addresses, set the record back to grey (DNS only) in Cloudflare")


def certificate() -> None:
    ctx = ssl.create_default_context()
    with socket.create_connection((DOMAIN, 443), timeout=20) as sock, ctx.wrap_socket(sock, server_hostname=DOMAIN) as tls:
        cert = tls.getpeercert()
    expires = dt.datetime.fromtimestamp(ssl.cert_time_to_seconds(cert["notAfter"]), dt.timezone.utc)
    days = (expires - dt.datetime.now(dt.timezone.utc)).days
    names = {v for k, v in cert.get("subjectAltName", ()) if k == "DNS"}
    check(set(HOSTS) <= names, "certificate covers both addresses", f"certificate covers {sorted(names)}, not both {HOSTS}")
    check(days >= MIN_DAYS, f"certificate valid until {expires:%d %b %Y} ({days} days)",
          f"certificate expires {expires:%d %b %Y} ({days} days) and has not renewed. Check GitHub repo "
          "Settings > Pages (custom domain, Enforce HTTPS) and that Cloudflare records are grey")


def fetch(host: str, path: str, secure: bool) -> tuple[int, str]:
    conn = (http.client.HTTPSConnection if secure else http.client.HTTPConnection)(host, timeout=20)
    conn.request("HEAD", path, headers={"User-Agent": "site-health-check"})
    r = conn.getresponse()
    return r.status, r.getheader("Location", "")


def pages() -> None:
    home = f"https://{DOMAIN}/"
    status, _ = fetch(DOMAIN, "/", True)
    check(status == 200, f"{home} loads", f"{home} returned {status}")
    for host, secure in ((DOMAIN, False), ("www." + DOMAIN, False), ("www." + DOMAIN, True)):
        url = f"{'https' if secure else 'http'}://{host}/"
        status, loc = fetch(host, "/", secure)
        check(status in (301, 308) and loc == home, f"{url} redirects to {home}", f"{url} returned {status} {loc}")


for step in (dns, certificate, pages):
    try:
        step()
    except Exception as e:  # network or TLS failure is itself a problem worth reporting
        check(False, "", f"{step.__name__}: {e}")

if problems:
    print(f"\n{len(problems)} problem(s) found.")
    sys.exit(1)
print("\nAll checks passed.")
