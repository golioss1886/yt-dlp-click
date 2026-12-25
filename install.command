#!/bin/zsh
set -eu
cd -- "${0:A:h}"
export PATH="${PATH}:/opt/homebrew/bin:/usr/local/bin:${HOME}/.local/bin:${HOME}/.deno/bin"
if (( $# > 1 )) || [[ $# == 1 && "$1" != --check ]]; then
  print -u2 'Usage: ./install.command [--check]'
  exit 2
fi

# Finder may start with a minimal PATH. Avoid invoking the macOS developer tools
# installer just to discover whether a usable copy of Python is present.
find_setup_python() {
  local candidate
  for candidate in /opt/homebrew/bin/python3 /usr/local/bin/python3 "${commands[python3]:-}" /usr/bin/python3; do
    [[ -x "$candidate" ]] || continue
    if [[ "$candidate" == /usr/bin/python3 ]] && ! /usr/bin/xcode-select -p >/dev/null 2>&1; then
      continue
    fi
    if "$candidate" -I -B -c 'import sys; sys.exit(sys.version_info < (3, 9))' 2>/dev/null; then
      interpreter="$candidate"
      return 0
    fi
  done
  return 1
}

if ! find_setup_python; then
  print -u2 'Python 3.9+ required / 需要 Python 3.9 以上版本'
  print -u2 'https://www.python.org/downloads/macos/  ·  brew install python'
  if [[ $# == 0 && -t 0 ]] && command -v brew >/dev/null; then
    read -r 'answer?Install Python with Homebrew? 透過 Homebrew 安裝 Python？ [y/N] ' || exit 1
    [[ "$answer" == [yY] || "$answer" == [yY][eE][sS] ]] || exit 1
    brew install python
    rehash
    find_setup_python || exit 1
  else
    exit 1
  fi
fi
exec "$interpreter" -I -B native/install.py "$@"
