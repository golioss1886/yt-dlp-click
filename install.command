#!/bin/zsh
set -eu
cd -- "${0:A:h}"
# Finder launches with a shorter search path than an interactive shell.
export PATH="${PATH}:/opt/homebrew/bin:/usr/local/bin:${HOME}/.local/bin"
for interpreter in /opt/homebrew/bin/python3 /usr/local/bin/python3 python3; do
  if command -v "$interpreter" >/dev/null && "$interpreter" -c 'import sys; sys.exit(sys.version_info < (3, 9))'; then
    exec "$interpreter" native/install.py
  fi
done
print -u2 '需要 Python 3.9 或更新版本。可透過 Homebrew 安裝：brew install python'
exit 1
