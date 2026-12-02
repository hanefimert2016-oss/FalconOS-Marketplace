# FalconOS Marketplace

Source registry and automatic GitHub Releases distributor for **FalconOS**.

## .app.pkg packages
Every app consists of `apps/<app-id>/manifest.json` and `main.fsh`.
The builder generates `<id>-v<version>.app.pkg` containing a valid FAPP/1 UTF-8 (ASCII) script
and `<id>-v<version>.app.pkg.sha256` for integrity checking.
Each *version* receives its own immutable GitHub Release, tagged `app-<id>-v<version>`.

## Publish
1. Develop your FAPP/1 app with Codedium Studio or edit its source files manually.
2. Submit the app's source via a Pull Request to this repository.
3. Review and merge the PR to the `main` branch.
4. GitHub Actions validates, builds and publishes a release asset for each newly tagged version.
5. GitHub Actions regenerates the immutable native package snapshot and commits `site/native/catalog.fcat` on `main`. Build27 and later enable native certificate-validated HTTPS and SHA-256 on real Wi-Fi; earlier builds may require a VM bridge.

To update an app, increment `version` in the manifest. Existing releases are never replaced.

## Limitations
GitHub Releases have storage policies; they are *not unlimited storage*.
GitHub Docs currently says each release asset must be under 2 GiB, up to 1000 assets per release,
with no stated total release-size or bandwidth limit. Our **current FAPP/1 app limit is 4096 bytes**,
independent of those release limits. Native ELF binaries, full browser networking and persistent
app filesystem are not yet supported by FalconOS. This store distributes small safe scripts.

Build and test locally:
```bash
python3 tools/build_packages.py --all --output dist
python3 -m unittest discover -s tests -v
```

The browser IDE source lives in `site/index.html`. It can validate, preview, import an existing `.app.pkg`, export a `.app.pkg` or the two required source files, and guide contributors to a GitHub fork/PR. It does not ask for GitHub tokens or merge submissions automatically.

## Enable the website once
The `Publish Codedium + Marketplace website` workflow saves the static website as an Actions artifact even when Pages is disabled. To serve it publicly, the **repository owner** must open **Settings → Pages → Build and deployment** and select **GitHub Actions** as the source. Re-run the workflow after enabling it. A successful preview-artifact workflow run alone does not mean the public Pages URL is live.

The marketplace web UI lists published GitHub Release assets and exposes each asset's `.sha256` sidecar. Users must verify downloaded files; a checksum is **not** a publisher identity signature. Build26 demonstrated native Wi-Fi and HTTPS on physical hardware; Build27 enables the native catalog. The experimental `feature/marketplace-codedium` FalconOS branch uses a QEMU serial-to-host HTTPS bridge, not direct guest HTTPS.

## AeroFlow V2 verified app collection (October 2026)

The native FAPP/1 collection now includes **Device Doctor**, **Calendar Desk**, **Code Lab**, **Workspace Hub**, and **Design Studio**. They use the already available native FalconOS APIs through four intentionally permission-limited GUI buttons. These are lightweight sandbox-policy scripts, **not Linux/Windows native binaries**. See source under `apps/<id>` and the exact SHA-256-checked package snapshot under `site/native/`. Install with FalconOS Discover while the Marketplace HTTPS bridge is active.

## Native Discover and exported packages

1. Export a valid .app.pkg in Codedium. It remains inert until explicitly installed or run.
2. On a development computer in your fork, run `python3 tools/import_fapp.py path/to/your.app.pkg` (add `--update` for an existing ID with a newer version).
3. Run `python3 tools/sync_native.py` and the tests. Review the generated source, commit and submit a PR. The publisher releases reviewed bytes and refreshes native Discover after merge.
4. F5 in Discover retrieves the current native catalog. Install/update validates SHA-256 and FAPP/1 structure.
5. No GitHub tokens are embedded in the OS. Direct authenticated guest uploads are not yet implemented; contributions use a reviewed PR.
6. Updater reads the separate updates branch. Physical OS boot-media replacement is not implemented; FAPP scripts do not gain unrestricted administrator access.
