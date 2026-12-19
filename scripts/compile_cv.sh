#!/usr/bin/env bash
# Run on the ephemeral GitHub runner. Keep the source and TeX logs out of Pages.
set -euo pipefail
umask 077
if [[ -z ${OVERLEAF_GIT_TOKEN:-} ]]; then
    if [[ -n ${OVERLEAF_CV_PDF_URL:-} ]]; then
        exec python scripts/sync_cv.py
    fi
    echo "::error::Overleaf Git token is missing. Keeping the current PDF."
    exit 1
fi
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cat > "$work/askpass" <<'ASK'
#!/bin/sh
printf '%s\n' "$OVERLEAF_GIT_TOKEN"
ASK
chmod 700 "$work/askpass"
GIT_ASKPASS="$work/askpass" GIT_TERMINAL_PROMPT=0 git -c credential.helper= \
    clone --quiet --no-checkout https://git@git.overleaf.com/63d321d7517db7dd0042fa1f "$work/repo"
unset OVERLEAF_GIT_TOKEN OVERLEAF_CV_PDF_URL
for file in Resume.tex my_cv.cls; do
    git -C "$work/repo" show "HEAD:$file" > "$work/$file"
done
# Fix timestamps to the project revision so repeated runs produce the same PDF.
SOURCE_DATE_EPOCH=$(git -C "$work/repo" log -1 --format=%ct)
export SOURCE_DATE_EPOCH FORCE_SOURCE_DATE=1
if ! command -v pdflatex >/dev/null; then
    sudo apt-get -qq update
    sudo apt-get -qq install -y --no-install-recommends texlive-latex-extra texlive-fonts-recommended texlive-science
fi
(
    cd "$work"
    for pass in 1 2; do
        if ! openin_any=p pdflatex -no-shell-escape -halt-on-error -interaction=nonstopmode \
            -jobname=Resume '\pdftrailerid{}\input{Resume.tex}' > build.log; then
            echo "::error::CV compilation failed. Keeping the current PDF."
            grep -E "^! LaTeX Error: File .[a-zA-Z0-9_.-]+. not found" build.log || true
            exit 1
        fi
    done
)
python scripts/sync_cv.py --file "$work/Resume.pdf"
