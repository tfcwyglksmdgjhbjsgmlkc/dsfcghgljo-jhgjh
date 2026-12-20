#!/bin/bash
# Install apt packages with retries (runner mirrors sometimes fail).
for i in 1 2 3 4 5; do
  sudo apt-get update -q -o Acquire::Retries=3 && sudo apt-get install -y -q -o Acquire::Retries=3 --no-install-recommends "$@" && exit 0
  echo "apt attempt $i failed, retrying"; sleep $((i * 10))
done
exit 1
