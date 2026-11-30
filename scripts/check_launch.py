"""Exercise the keyless judge launch from a fresh checkout. Uses only Python stdlib locally."""

import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps" / "web"
BASE = "http://localhost:3000"


def run(command, *, cwd, env):
    print("+", " ".join(command), flush=True)
    subprocess.run(command, cwd=cwd, env=env, check=True)


def main():
    if (ROOT / ".env").exists():
        raise SystemExit("Run this check in a fresh checkout without a .env file.")
    env = os.environ.copy()
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            env.pop(line.split("=", 1)[0], None)
    for key in ("COMPOSE_ENV_FILES", "COMPOSE_FILE", "COMPOSE_PROFILES", "COMPOSE_PROJECT_NAME"):
        env.pop(key, None)
    env["COMPOSE_DISABLE_ENV_FILE"] = "1"
    env["ORDERSIR_E2E_MODE"] = "live"
    env["ORDERSIR_TEST_URL"] = BASE
    npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
    if npm is None:
        raise SystemExit("Install Node.js and npm to run the browser acceptance checks.")

    run(["git", "rev-parse", "HEAD"], cwd=ROOT, env=env)
    run(["docker", "compose", "config", "--quiet"], cwd=ROOT, env=env)
    start = time.monotonic()
    run(["docker", "compose", "up", "--build", "-d", "--wait"], cwd=ROOT, env=env)
    print(f"Build and startup took {time.monotonic() - start:.1f} s.", flush=True)
    run(["docker", "compose", "ps"], cwd=ROOT, env=env)
    with urlopen(BASE + "/", timeout=10) as response:
        html = response.read().decode()
    if "<title>OrderSir</title>" not in html or 'data-testid="app-root"' not in html:
        raise SystemExit("Port 3000 did not return the OrderSir entry page.")
    with urlopen(BASE + "/api/v1/health", timeout=10) as response:
        health = json.load(response)
    with urlopen(BASE + "/api/v1/config", timeout=10) as response:
        config = json.load(response)
    if health != {"status": "ok"} or not config["demo_mode"]:
        raise SystemExit("Demo readiness check failed.")
    for service, backend in (("speech", "manual"), ("extraction", "rules"), ("storage", "local")):
        if config[service] != {"active_backend": backend, "provider_status": "key_missing"}:
            raise SystemExit(f"Unexpected keyless service configuration for {service}.")
    print("Entry page, database readiness and all three keyless provider states passed.", flush=True)

    run([npm, "ci", "--no-audit", "--no-fund"], cwd=WEB, env=env)
    if not env.get("ORDERSIR_BROWSER_CHANNEL"):
        run([npm, "exec", "--", "playwright", "install", "chromium"], cwd=WEB, env=env)
    run([npm, "run", "test:e2e", "--", "demo-entry.spec.ts", "--grep-invert", "disabled demo"],
        cwd=WEB, env=env)


if __name__ == "__main__":
    main()
