#!/bin/sh
# harness/wdkexport.sh DEST - the WDK's source, as committed at HEAD, into
# DEST (nitros9-languages' wildbits/wdk; D130 step d). Only committed files
# go (git archive): what the import commit names is exactly devsys's HEAD.
# wdk/README.md and wdk/gitignore become DEST's README.md and .gitignore.
# DEST must not exist or be empty: to refresh a copy, remove it first in
# that repository (git rm -r), so deleted files go too.
set -e
dest=$1
[ -n "$dest" ] || { echo "usage: $0 DEST" >&2; exit 2; }
if [ -d "$dest" ] && [ -n "$(ls -A "$dest")" ]; then
    echo "$0: $dest is not empty" >&2; exit 1
fi
mkdir -p "$dest"
dest=$(cd "$dest" && pwd)       # absolute: the archive is made from devsys's top
top=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
cd "$top"
paths="GNUmakefile was wlink wcc make modjoin ncl native fpo9 check install"
git archive HEAD $paths | tar -x -C "$dest"
git show HEAD:wdk/README.md >"$dest/README.md"
git show HEAD:wdk/gitignore >"$dest/.gitignore"
echo "$dest: devsys $(git rev-parse --short HEAD), $(git ls-tree -r --name-only HEAD $paths | wc -l) files"
