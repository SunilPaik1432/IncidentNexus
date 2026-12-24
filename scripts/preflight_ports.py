#!/usr/bin/env python3
"""Safe host port preflight check for IncidentNexus (non-destructive)."""

import os
import socket

PORTS = [
    ("FRONTEND_PORT", int(os.getenv("FRONTEND_PORT", "8090")), "Web UI (Nginx)"),
    ("BACKEND_PORT", int(os.getenv("BACKEND_PORT", "8000")), "FastAPI Backend"),
    ("MAILPIT_UI_PORT", int(os.getenv("MAILPIT_UI_PORT", "8025")), "Mailpit Web UI"),
]


def is_port_in_use(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def main() -> int:
    conflicts = []
    for env_name, port, label in PORTS:
        in_use = is_port_in_use(port)
        status = "IN USE" if in_use else "AVAILABLE"
        print(f"[{status}] {label} ({env_name}={port} on 127.0.0.1)")
        if in_use:
            conflicts.append((env_name, port))

    if conflicts:
        print("\nPort conflict detected. Override in .env or environment before running Docker Compose:")
        for env_name, port in conflicts:
            print(f"  {env_name}={port + 1}")
        return 1

    print("\nAll configured IncidentNexus host ports are available.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
