#!/bin/sh
# A minimal in-guest suite. Replace this directory with a trusted test bundle.
set -eu
test -d "$LAB_APP"
test -f "$LAB_SHOW"
test "$LAB_HOST" = 127.0.0.1
nc -z -w 5 "$LAB_HOST" "$LAB_PORT"
printf 'Guest suite: %s %s listening on %s:%s\n' "$LAB_PRODUCT" "$LAB_VERSION" "$LAB_HOST" "$LAB_PORT"
