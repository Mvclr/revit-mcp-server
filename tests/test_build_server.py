import os
import subprocess
from pathlib import Path

import pytest


@pytest.mark.build
def test_build_server_exe_exists_after_build():
    if os.environ.get("RUN_BUILD_TESTS") != "1":
        pytest.skip("set RUN_BUILD_TESTS=1 to invoke PyInstaller build")

    repo_root = Path(__file__).resolve().parents[1]
    build_script = repo_root / "packaging" / "build.ps1"
    subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(build_script),
            "-Target",
            "server",
        ],
        cwd=repo_root,
        check=True,
    )

    server_exe = repo_root / "packaging" / "dist" / "revit-mcp-server.exe"
    assert server_exe.exists()
    assert server_exe.stat().st_size > 5 * 1024 * 1024


def test_build_script_requires_pinned_pyrevit_manifest_for_installer():
    repo_root = Path(__file__).resolve().parents[1]
    build_script = (repo_root / "packaging" / "build.ps1").read_text(encoding="utf-8")
    installer_script = (repo_root / "packaging" / "installer.iss").read_text(encoding="utf-8")

    assert "Get-PinnedPyRevitInstaller" in build_script
    assert "REPLACE_WITH_SHA256_OF_PINNED_INSTALLER" in build_script
    assert "Source: \"{#PyRevitInstaller}\"" in installer_script
    assert "#ifdef PyRevitInstaller" not in installer_script
