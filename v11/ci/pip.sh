#!/bin/bash
for i in 1 2 3; do pip install -q --no-cache-dir "$@" && exit 0; echo "pip attempt $i failed"; sleep 15; done
exit 1
