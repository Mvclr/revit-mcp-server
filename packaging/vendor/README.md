# Pinned pyRevit Installer

Place the release-approved pyRevit CLI installer in this directory as:

```text
pyRevit_CLI_signed.exe
```

Then update `pyrevit-pinned.json` with:

- `version`: the pinned pyRevit release version.
- `sha256`: `Get-FileHash .\pyRevit_CLI_signed.exe -Algorithm SHA256`.
- `source`: the release page or internal artifact URL used to obtain the installer.

`packaging/build.ps1` validates this manifest before compiling the installer.
