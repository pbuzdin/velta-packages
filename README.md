# velta-packages

GitHub Pages APT repositories for Velta CLI, served at
<https://pbuzdin.github.io/velta-packages/>.

- `linux/` — Debian/Ubuntu x86_64 (`Architecture: amd64`) flat APT repository.
- `termux/` — Android Termux arm64 (`Architecture: aarch64`) flat APT repository.

Termux setup targets arm64 (`aarch64`) apt-based Termux on its host shell (not
`pacman` Termux or `proot-distro`). If `pkg update` aborts during Termux's main
mirror check, use `termux-change-repo` or `apt update && apt install -y velta-cli`.

Setup instructions live on the [index page](https://pbuzdin.github.io/velta-packages/).

## Updates

`.github/workflows/update-apt.yml` runs every 15 minutes (and on manual
dispatch), finds the newest stable `cli-vX.Y.Z` GitHub Release of
`pbuzdin/velta` that has `.deb` assets, downloads them and regenerates
`Packages`, `Packages.gz` and `Release` using only this repository's
`GITHUB_TOKEN`. After a push to `main`, GitHub Pages publishes the branch.

The `verify` job tests an end-to-end `apt install` of `velta-cli` in an Ubuntu
24.04 Docker container against a local HTTP server serving this repository,
checks the Termux `.deb` metadata and confirms the binary is an Android bionic
executable (`/system/bin/linker64`).
