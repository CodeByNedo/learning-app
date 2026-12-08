# Windows updates

## For users

Ajde checks for a new published stable version when it starts and, from 0.2.1, every 30 minutes while running. If one is available, a banner offers **Download update** and **Later**. You can also check under **Settings → Application updates**.

1. Choose **Download update** to download the new Windows installer.
2. Close Ajde, then run the installer. It updates the existing installation.
3. Open Ajde again. Local subjects, notes, tasks, schedules and study history remain in `%LOCALAPPDATA%\Ajde\data`.

**Later** dismisses the banner for the current app run. You can still download through Settings. Ajde does not install updates automatically or restart itself. Version 0.2.0 already supports this notification and download flow; users need to reopen it or check Settings after a release is published.

## For maintainers

Code pushes do not notify installed users. The updater only accepts a newer published stable GitHub Release with the exact matching `Ajde-Setup-X.Y.Z.exe` asset. Drafts and prereleases do not qualify.

1. Update `version.py` and the installer fallback version, then add notes to `CHANGELOG.md`.
2. Run `powershell -File .\build-release.ps1` from the repository. This runs tests and creates the installer, ZIP and checksums under ignored `release/`.
3. Test the packaged build using an isolated data directory. Review the installer, scan the artifacts, and verify existing user data is retained.
4. Commit and push the source. Create a **draft** release tagged `vX.Y.Z` at that exact commit.
5. Attach `Ajde-Setup-X.Y.Z.exe`, `Ajde-X.Y.Z-Windows.zip` and `SHA256SUMS.txt`. Copy the version's changelog entry into the release notes.
6. Publish as a stable release only when it is ready for users. Until then, leave it as a draft.

Use the same installer application ID and data location on upgrades. Never include `instance/`, `.env`, personal PDFs or local backups in a release.
