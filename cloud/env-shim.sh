#!/usr/bin/bash
# Linked into ~/.local/bin as env and printenv by cloud/setup.sh: a listing of the environment lands in the session's
# log, so it hides every secret's value. A command env runs still gets the real ones. `set` and `export -p` still show them.
case "${0##*/}" in env|printenv) ;; *) return 0 ;; esac  # sourced: some installers keep a profile script at this path
me=${0##*/} dump=1
if [ "$me" = env ]; then
  skip=""
  for a in "$@"; do
    [ -n "$skip" ] && { skip=""; continue; }
    case "$a" in
      -u|--unset|-C|--chdir) skip=1 ;;
      -S*|--split-string*) dump=""; break ;;
      -*|*=*) ;;
      *) dump=""; break ;;
    esac
  done
fi
if [ -n "$dump" ]; then
  shopt -s nocasematch
  for name in $(compgen -e); do
    [[ "$name" =~ key|token|secret|passw|credential ]] && export "$name=(hidden)"
  done
fi
exec "/usr/bin/$me" "$@"
