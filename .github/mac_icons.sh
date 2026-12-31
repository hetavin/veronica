# Does the icon service of this GitHub Mac answer? On macos-26-intel it does not (measured on 2026-12-31 with checks/mac_look.py, a restart does not help).
# Then every program with an icon hangs, also without Veronica, and a test with windows says nothing. On every other Mac this is an error
"$HOME/veronica_env/bin/python" -c "
import AppKit as K
K.NSWorkspace.sharedWorkspace().iconForFile_('/System/Library/CoreServices/Finder.app').TIFFRepresentation()" & p=$!
for _ in $(seq 1 25); do
  if ! kill -0 $p 2>/dev/null; then wait $p && { echo "windows=yes" >> "$GITHUB_OUTPUT"; echo "icons work"; exit 0; }; exit 1; fi
  sleep 1
done
kill -9 $p
echo "windows=no" >> "$GITHUB_OUTPUT"
echo "   NOT TESTED here: clicks, keys, windows, closing apps. The icon service of this Mac does not answer"
[ "$1" = macos-26-intel ]
