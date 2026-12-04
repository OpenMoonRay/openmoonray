#!/usr/bin/env bash
# B027: see building/MAINTAINERS.md#b027 (scope and limits of library leak detection).
# Lists installed binaries that link libraries from outside the profile prefix.
# Usage: check-leaks.sh <rocky9|macos> <prefix>...
# Exits non-zero if anything is found. Run it after a build, or when you get a
# "Library not loaded" error.
set -euo pipefail
if [ "$#" -lt 2 ]; then
  echo "Usage: check-leaks.sh <rocky9|macos> <prefix>..." >&2
  exit 1
fi
os=$1; shift
prefixes=("$@")
case "$os" in
  rocky9) inspector=readelf ;;
  macos) inspector=otool ;;
  *) echo "ERROR: Unsupported platform: $os" >&2; exit 1 ;;
esac
if ! command -v "$inspector" >/dev/null; then
  echo "ERROR: Required library inspector not found: $inspector" >&2
  exit 1
fi
for prefix in "${prefixes[@]}"; do
  if [ ! -d "$prefix" ]; then
    echo "ERROR: Installation prefix is not a directory: $prefix" >&2
    exit 1
  fi
done
here=$(cd "$(dirname "$0")" && pwd)

provided=$(mktemp)   # names of the libraries the prefixes contain
files=$(mktemp)      # every binary to check
found=$(mktemp)      # the leaks
trap 'rm -f "$provided" "$files" "$found"' EXIT

allowed=()
if [ "$os" != macos ]; then
  allowlist="$here/../profiles/system-libs-$os.txt"
  if [ ! -r "$allowlist" ]; then
    echo "ERROR: Cannot read system-library list: $allowlist" >&2
    exit 1
  fi
  while IFS= read -r pattern || [ -n "$pattern" ]; do
    case "$pattern" in ''|\#*) continue ;; esac
    allowed+=("$pattern")
  done < "$allowlist"
fi

# Starting a process is the slow part, so list files in batches (-exec ... +)
# and judge each distinct dependency only once.
echo "Listing the libraries the prefixes provide..."
find "${prefixes[@]}" \( -type f -o -type l \) \( -name '*.so*' -o -name '*.dylib' \) \
  -exec basename -a {} + | sort -u > "$provided"
find "${prefixes[@]}" -type f \( -name '*.so*' -o -name '*.dylib' -o -path '*/bin/*' \) > "$files"
total=$(wc -l < "$files" | tr -d ' ')

# Prints the libraries a file links against.
list_dependencies() {
  if [ "$os" = macos ]; then
    otool -L "$1" | sed -n 's/^[[:space:]]*\(.*\) (compatibility version .*$/\1/p'
  else
    readelf -d "$1" | sed -n 's/.*Shared library: \[\(.*\)\]/\1/p'
  fi
}

# Succeeds if a dependency may be used: it comes from the prefix or is an allowed system library.
is_acceptable() {
  local dep=$1 prefix pattern
  if [ "$os" = macos ]; then
    case $dep in
      /usr/lib/*|/System/*) return 0 ;;
      @*) grep -qxF "${dep##*/}" "$provided" && return 0 ;;   # @rpath/libfoo.dylib
    esac
    for prefix in "${prefixes[@]}"; do
      case $dep in "$prefix"/*) return 0 ;; esac
    done
    return 1
  fi
  grep -qxF "$dep" "$provided" && return 0
  for pattern in "${allowed[@]}"; do
    if [[ "$dep" == $pattern ]]; then return 0; fi
  done
  return 1
}

echo "Checking $total files..."
accepted=$'\n'   # full dependency names already found acceptable
count=0
checked=0
while IFS= read -r file; do
  count=$((count + 1))
  if [ $((count % 500)) -eq 0 ]; then echo "  $count/$total files (${SECONDS}s)"; fi

  # bin/ also contains scripts; inspect only ELF and thin/universal Mach-O files.
  magic=$(od -An -tx1 -N4 "$file" | tr -d ' \n')
  case "$magic" in
    7f454c46|feedface|cefaedfe|feedfacf|cffaedfe|cafebabe|bebafeca|cafebabf|bfbafeca) ;;
    *) continue ;;
  esac
  if ! dependencies=$(list_dependencies "$file"); then
    echo "ERROR: $inspector could not inspect: $file" >&2
    exit 1
  fi
  checked=$((checked + 1))
  while IFS= read -r dep; do
    [ -n "$dep" ] || continue
    case $accepted in *$'\n'"$dep"$'\n'*) continue ;; esac
    if is_acceptable "$dep"; then
      accepted+="$dep"$'\n'
    else
      echo "$file -> $dep" >> "$found"
    fi
  done <<< "$dependencies"
done < "$files"
if [ "$checked" -eq 0 ]; then
  echo "ERROR: No native binaries found to inspect." >&2
  exit 1
fi
echo "Done in ${SECONDS}s."

if [ -s "$found" ]; then
  echo "Libraries linked from outside the prefix:"; sort -u "$found"; exit 1
fi
echo "No host library leaks found."
