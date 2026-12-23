"""Attach to an already funded, short-lived research sandbox. Never provision here."""
from datetime import datetime
import io
import json
import math
import os
from pathlib import Path
import secrets
import tarfile
import time

from .dataset import GRADE

PIN = "0df444a360eaa60ab8c11dca51a86af692955474"
API = "https://app.daytona.io/api"


def preflight(now):
    """The project key cannot read billing. Require a recent operator wallet check."""
    path = os.environ.get("LEANADAPT_DAYTONA_CHECK")
    if not path:
        raise RuntimeError("Missing free-credit check. See pilot/eval/DAYTONA.md")
    check = json.loads(Path(path).read_text())
    if not isinstance(check, dict) or not all(
        isinstance(check.get(k), str) and check[k].strip() for k in ("organization_id", "sandbox_id")
    ):
        raise ValueError("Missing Daytona organization or sandbox ID")
    for k in ("checked_at", "free_usd_available"):
        if type(check.get(k)) not in (float, int) or not math.isfinite(check[k]):
            raise ValueError("Missing or invalid Daytona wallet evidence")
    if not 0 <= now - check["checked_at"] <= 1200 or check["free_usd_available"] < 1:
        raise ValueError("Stale or insufficient Daytona free credits")
    return check


def guard(sandbox, check, now):
    if (sandbox.id != check["sandbox_id"] or sandbox.organization_id != check["organization_id"]
            or sandbox.state != "started" or sandbox.public or sandbox.gpu != 0
            or (sandbox.cpu, sandbox.memory, sandbox.disk) != (4, 8, 10)
            or sandbox.auto_delete_interval != 0 or not sandbox.auto_destroy_at):
        raise ValueError("Daytona requires the verified private ephemeral CPU sandbox")
    expiry = datetime.fromisoformat(sandbox.auto_destroy_at.replace("Z", "+00:00"))
    if expiry.tzinfo is None or not now + 390 <= expiry.timestamp() <= check["checked_at"] + 1200:
        raise ValueError("Daytona lifetime outside the verified window")


def bundle(data):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as archive:
        def put(name, text):
            raw = text.encode()
            info = tarfile.TarInfo(name)
            info.size = len(raw)
            info.mode = 0o644
            archive.addfile(info, io.BytesIO(raw))
        put("Grade.lean", data["source"])
        put("remote.py", (GRADE / "remote.py").read_text())
        for i, job in enumerate(data["jobs"]):
            put(f"{i}.json", json.dumps(job, ensure_ascii=False))
    return buf.getvalue()


def verify(data):
    if data["mathlib"] != PIN:
        raise ValueError("Unexpected Mathlib pin")
    check = preflight(time.time())
    key = os.environ.get("DAYTONA_API_KEY")
    if not key:
        raise RuntimeError("DAYTONA_API_KEY required for the verified sandbox")
    try:
        from daytona import Daytona, DaytonaConfig
    except ImportError:
        raise RuntimeError("Install the Daytona SDK as described in pilot/eval/DAYTONA.md") from None
    try:
        client = Daytona(DaytonaConfig(api_key=key, api_url=API, otel_enabled=False))
        sb = client.get(check["sandbox_id"], request_timeout=15)
        guard(sb, check, time.time())
        remote = "/tmp/leanadapt-" + secrets.token_hex(16) + ".tgz"
        sb.fs.upload_file(bundle(data), remote, timeout=20)
        # Match the single-thread worker settings from the archived CPU replay.
        script = f"""set -eu
cd /opt/leanadapt
dir=$(mktemp -d /opt/leanadapt/job.XXXXXXXX)
trap 'rm -rf -- "$dir" {remote}' EXIT
test "$(git -C mathlib rev-parse HEAD)" = {PIN}
test "$(cat mathlib/lean-toolchain)" = leanprover/lean4:v4.33.1
test -s mathlib/.lake/build/lib/lean/Mathlib.olean
cd "$dir"
tar xzf {remote}
chmod 755 .
sed 's|env={{|env={{"LD_LIBRARY_PATH":"/toolchain/lib/lean:/toolchain/lib",|;s|"-j","3","Grade.lean"|"-j","1","-DmaxErrors=30000","Grade.lean"|' remote.py > worker.py
timeout 340 python3 -I worker.py"""
        result = sb.process.exec(script, timeout=365)
    except ValueError:
        raise
    except Exception as exc:
        raise RuntimeError(f"Daytona verification failed ({type(exc).__name__})") from None
    if result.exit_code or len(result.result) >= 1_000_000:
        raise RuntimeError(f"Daytona worker failed or exceeded output limit (exit {result.exit_code})")
    return result.result
