# Only for the throwaway Macs of GitHub: on macos-26-intel the icon service of macOS does not answer (measured with checks/mac_look.py), then every app with an icon hangs.
# Restart it and see if it answers. Never part of Veronica itself
ask() { "$HOME/veronica_env/bin/python" -c "
import AppKit as K
K.NSWorkspace.sharedWorkspace().iconForFile_('/System/Library/CoreServices/Finder.app').TIFFRepresentation(); print('icons work')" & p=$!; for _ in $(seq 1 ${1:-10}); do kill -0 $p 2>/dev/null || { wait $p; return $?; }; sleep 1; done; kill -9 $p; return 1; }
ps -Ao pid,etime,stat,comm | grep -i iconserv
ask && exit 0
for i in 1 2 3; do
  echo "no icons, restart $i"
  sudo killall -9 iconservicesd iconservicesagent
  [ $i = 1 ] || sudo rm -rf /Library/Caches/com.apple.iconservices.store
  sleep 3
  ask 20 && exit 0
done
echo "the icon service stays broken"; ps -Ao pid,etime,stat,comm | grep -i iconserv; exit 1
