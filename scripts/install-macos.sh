#!/bin/sh
set -eu
umask 077

usage() {
    printf '%s\n' 'Usage: ./scripts/install-macos.sh [--replace]' \
        'Installs the Codex skill for this user. Fetches dependencies and uses Homebrew for missing tools.' \
        'Use --replace to back up and replace an existing installation.'
}

replace=false
case "${1:-}" in
    --replace) replace=true; shift ;;
    --help|-h) usage; exit 0 ;;
esac
if [ "$#" -ne 0 ]; then usage >&2; exit 2; fi
if [ "$(uname -s)" != Darwin ]; then
    printf '%s\n' 'This installer requires macOS. See README.md for Windows and Linux.' >&2
    exit 1
fi

source_dir=$(CDPATH='' cd -- "$(/usr/bin/dirname "$0")/.." && pwd)
agents="$HOME/.agents"
destination="$agents/skills/kordoc-typst"
state="$HOME/.local/share/kordoc-typst"
if { [ -e "$destination" ] || [ -L "$destination" ]; } && ! "$replace"; then
    printf '%s\n' 'KORDOC-Typst already exists. Use --replace to keep a backup and update it.' >&2
    exit 1
fi

export PATH="${PATH:-/usr/bin:/bin}:/opt/homebrew/bin:/usr/local/bin"
export HOMEBREW_NO_AUTO_UPDATE=1 HOMEBREW_NO_INSTALL_CLEANUP=1
brew=$(command -v brew) || {
    printf '%s\n' 'Install Homebrew first from https://brew.sh and rerun this installer.' >&2
    exit 1
}
brew_prefix=$("$brew" --prefix)
export PATH="$brew_prefix/bin:$PATH"
mkdir -p "$agents/skills" "$state"
lock="$state/install.lock"
if ! mkdir "$lock"; then
    printf '%s\n' "Another installation is using $lock." >&2
    exit 1
fi

runtime=
candidate=
backup=
installed=false
cleanup() {
    if [ -n "$runtime" ] && [ "$(readlink "$destination/scripts/runtime" 2>/dev/null || true)" = "$runtime" ]; then
        installed=true
    fi
    if ! "$installed"; then
        if [ -n "$backup" ] && { [ -e "$backup/kordoc-typst" ] || [ -L "$backup/kordoc-typst" ]; }; then
            if [ ! -e "$destination" ] && [ ! -L "$destination" ]; then
                mv "$backup/kordoc-typst" "$destination"
            fi
        fi
        [ -z "$runtime" ] || rm -rf -- "$runtime"
    fi
    [ -z "$candidate" ] || rm -rf -- "$candidate"
    rmdir "$lock"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

runtime=$(mktemp -d "$state/runtime.XXXXXX")
candidate=$(mktemp -d "$agents/.kordoc-typst.XXXXXX")
mkdir "$runtime/bin" "$runtime/fonts"

python=$(command -v python3 || true)
if [ -z "$python" ] || ! "$python" -c 'import sys; raise SystemExit(sys.version_info < (3, 10))'; then
    "$brew" install python@3.12
    python="$("$brew" --prefix python@3.12)/bin/python3.12"
fi
node=$(command -v node || true)
if [ -z "$node" ] || [ ! -x "${node%/*}/npm" ] || ! "$node" -e 'process.exit(Number(process.versions.node.split(".")[0]) < 20 ? 1 : 0)'; then
    "$brew" install node@22
    node="$("$brew" --prefix node@22)/bin/node"
fi
npm="${node%/*}/npm"
ln -s "$node" "$runtime/bin/node"

download_checked() {
    /usr/bin/curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
        --retry 2 --max-time 120 --output "$2" "$1"
    printf '%s  %s\n' "$3" "$2" | /usr/bin/shasum -a 256 -c -
}

case "$(uname -m)" in
    arm64) xpdf_bin=binARM; target=aarch64-apple-darwin; digest=470aa49a2298d20b65c119a10e4ff8808550453e0cb4d85625b89caf0cedf048 ;;
    x86_64) xpdf_bin=bin64; target=x86_64-apple-darwin; digest=4e91d8e1e33ab164f949c5762e01ee3faa585c8615a2a6bd5e3677fa8506b249 ;;
    *) printf '%s\n' 'Unsupported Mac architecture.' >&2; exit 1 ;;
esac
download_checked "https://github.com/typst/typst/releases/download/v0.14.2/typst-$target.tar.xz" "$runtime/typst.tar.xz" "$digest"
/usr/bin/tar -xOf "$runtime/typst.tar.xz" "typst-$target/typst" > "$runtime/bin/typst"
chmod 700 "$runtime/bin/typst"
rm "$runtime/typst.tar.xz"

if [ -x "$brew_prefix/bin/pdftotext" ] && [ -x "$brew_prefix/bin/pdftoppm" ]; then
    ln -s "$brew_prefix/bin/pdftotext" "$runtime/bin/pdftotext"
    ln -s "$brew_prefix/bin/pdftoppm" "$runtime/bin/pdftoppm"
else
    archive="$runtime/xpdf-tools.tar.gz"
    download_checked https://dl.xpdfreader.com/xpdf-tools-mac-4.06.tar.gz "$archive" c0a2992348c0407356cec39f2f4b2e73705fb77edc852a4e9196e222712451a8
    /usr/bin/tar -xOf "$archive" "xpdf-tools-mac-4.06/$xpdf_bin/pdftotext" > "$runtime/bin/pdftotext"
    chmod 700 "$runtime/bin/pdftotext"
    rm "$archive"
fi

font_base=https://raw.githubusercontent.com/notofonts/noto-cjk/Sans2.004/Sans/OTF/Korean
download_checked "$font_base/NotoSansCJKkr-Regular.otf" "$runtime/fonts/NotoSansCJKkr-Regular.otf" 6bcb2a0703aa137e874fc2dffa85f6c21ba9a67fa329e81b8c801663af7e992a
download_checked "$font_base/NotoSansCJKkr-Bold.otf" "$runtime/fonts/NotoSansCJKkr-Bold.otf" 26d0c6748500a0444844280b308f5b62c7ae92ac6c6ac88148e502dd211eb52a

"$python" -m venv "$runtime/venv"
"$runtime/venv/bin/python3" -m pip --disable-pip-version-check install --only-binary=:all: 'PyMuPDF==1.26.7'
PATH="${node%/*}:$PATH" "$npm" install --prefix "$runtime/npm" --registry https://registry.npmjs.org \
    --ignore-scripts --no-audit --no-fund 'kordoc@4.25.37'

for entry in README.md CHANGELOG.md LICENSE SKILL.md agents assets references scripts tests; do
    cp -R "$source_dir/$entry" "$candidate/"
done
ln -s "$runtime" "$candidate/scripts/runtime"
doctor=$("$candidate/scripts/run-local" doctor)
printf '%s\n' "$doctor"
printf '%s\n' "$doctor" | "$runtime/venv/bin/python3" -c '
import json, sys
data = json.load(sys.stdin)
required = ("typst", "kordoc", "node", "korean_font", "pdf_quality", "pdftotext")
missing = [key for key in required if not data.get(key)]
if missing:
    raise SystemExit("Unavailable after setup: " + ", ".join(missing))
'

if [ -e "$destination" ] || [ -L "$destination" ]; then
    if ! "$replace"; then printf '%s\n' 'Installation directory already exists.' >&2; exit 1; fi
    backup=$(mktemp -d "$state/backup.XXXXXX")
    /bin/mv -h "$destination" "$backup/kordoc-typst"
fi
/bin/mv -h "$candidate" "$destination"
installed=true
printf 'Installed %s\n' "$destination"
if [ -n "$backup" ]; then printf 'Previous installation: %s\n' "$backup/kordoc-typst"; fi
