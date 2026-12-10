"""
File: test_server_without_credentials.py
Purpose: Verifies the FastAPI service can start on a machine with no Google credentials.
Why it exists: tests/conftest.py replaces google.auth.default for the whole suite, which
    hid a startup crash that every fresh clone without a gcloud login would hit.
How it works: Imports the server module in a separate interpreter (outside the conftest
    mock) with Application Default Credentials made unavailable, and asserts it loads.
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CREDENTIAL_VARS = (
    "GOOGLE_APPLICATION_CREDENTIALS",
    "GOOGLE_CLOUD_PROJECT",
    "GOOGLE_API_KEY",
    "INTEGRATION_TEST",
)


def test_fast_api_app_imports_without_google_credentials(tmp_path: Path) -> None:
    env = {k: v for k, v in os.environ.items() if k not in CREDENTIAL_VARS}
    env["CLOUDSDK_CONFIG"] = str(tmp_path)  # no gcloud login or ADC file here
    env["NO_GCE_CHECK"] = "true"  # skip the Compute Engine metadata probe
    env["PYTHONPATH"] = str(ROOT)
    result = subprocess.run(
        [sys.executable, "-c", "import app.fast_api_app as m; print(m.app.title)"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 0, result.stderr[-2000:]
    assert "capability-arbitrator" in result.stdout
