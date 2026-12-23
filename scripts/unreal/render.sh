#!/bin/bash
# render.sh "scene1 scene2" [width] [samples]: still.sh behind a lock, because two Unreal runs do not fit in this PC's memory. Waits its turn.
L=~/films/unreal/dia/render.lock; until mkdir "$L" 2>/dev/null; do sleep 4; done; trap 'rmdir "$L"' EXIT
bash "$(dirname "$0")/still.sh" "$@"
