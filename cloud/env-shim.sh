#!/usr/bin/bash
# Linked into ~/.local/bin as env and printenv by cloud/setup.sh: a listing of the environment lands in the session's
# log, so it hides every value but a few harmless ones. A command env runs still
# gets the real ones. A reminder, not a wall: `set` and `export -p` still show them.
case "${0##*/}" in env|printenv) ;; *) return 0 ;; esac  # sourced: some installers keep a profile script at this path
me=${0##*/} dump=1
if [ "$me" = env ]; then
  skip=""
  for a in "$@"; do
    [ -n "$skip" ] && { skip=""; continue; }
    case "$a" in
      -u?*) ;;
      -*S*|--s*) dump=""; break ;;
      --*=*|[!-]*=*) ;;
      -*u|--u*) skip=1 ;;
      -*) ;;
      *) dump=""; break ;;
    esac
  done
fi
[ -n "$dump" ] || exec "/usr/bin/$me" "$@"
listed=()
for name in $(compgen -e); do
  case $name in PATH|HOME|PWD|USER|SHELL|LANG|TMPDIR) listed+=("$name=${!name}") ;; *) listed+=("$name=(hidden)") ;; esac
done
exec -c /usr/bin/env "${listed[@]}" "/usr/bin/$me" "$@"
