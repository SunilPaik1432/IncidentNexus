#!/usr/bin/env python3
"""Sample HMAC-SHA256 webhook sender for IncidentNexus."""

import argparse
import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.request
import uuid


def sign_payload(secret: str, timestamp: str, body: bytes) -> str:
    msg = timestamp.encode("utf-8") + b"." + body
    digest = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Send a signed SOC alert webhook to IncidentNexus.")
    parser.add_argument("--url", default="http://127.0.0.1:8090/api/v1/webhooks/incidents")
    parser.add_argument("--secret", default=os.getenv("WEBHOOK_SECRET", "dev-webhook-secret-change-in-prod"))
    parser.add_argument("--client-slug", default="fincore")
    parser.add_argument("--severity", default="P1", choices=["P1", "P2", "P3", "P4"])
    parser.add_argument("--title", default="EDR Ransomware Canary Triggered on FinCore Host")
    parser.add_argument("--owner-email", default="analyst@incidentnexus.dev")
    parser.add_argument("--idempotency-key", default=f"wh-{uuid.uuid4().hex[:10]}")
    parser.add_argument("--invalid-signature", action="store_true", help="Send an intentionally invalid signature")
    args = parser.parse_args()

    payload = {
        "external_id": args.idempotency_key,
        "title": args.title,
        "description": "Automated SIEM/EDR alert ingested via sample webhook script.",
        "client_slug": args.client_slug,
        "severity": args.severity,
        "owner_email": args.owner_email,
        "affected_systems": ["wkst-fin-042", "edr-sensor-09"],
    }
    raw_body = json.dumps(payload).encode("utf-8")
    timestamp = str(int(time.time()))
    signature = "sha256=deadbeefinvalid" if args.invalid_signature else sign_payload(args.secret, timestamp, raw_body)

    req = urllib.request.Request(
        args.url,
        data=raw_body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-Webhook-Timestamp": timestamp,
            "X-Webhook-Signature": signature,
            "Idempotency-Key": args.idempotency_key,
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            body = resp.read().decode("utf-8")
            print(f"HTTP {resp.status}: {body}")
            return 0
    except urllib.error.HTTPError as exc:
        print(f"HTTP {exc.code}: {exc.read().decode('utf-8')}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
