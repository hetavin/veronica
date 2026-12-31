"""How long does a Mac need to show a window? Each kind in its own program. If one hangs, macOS tells where (sample). For the Macs of GitHub
python checks/mac_look.py"""
import os, re, subprocess, sys, tempfile, time

PLAIN = """
import time, AppKit as K
a = K.NSApplication.sharedApplication(); a.setActivationPolicy_(0)
w = K.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(((200, 200), (400, 200)), 15, 2, False)
if ALERT:
    x = K.NSAlert.new(); x.setMessageText_('Test')
t = time.time(); w.makeKeyAndOrderFront_(None); w.display(); print('shown after', round(time.time() - t, 2), flush=True)
if ALERT:
    x.beginSheetModalForWindow_completionHandler_(w, None)
end = time.time() + 3
while time.time() < end:
    e = a.nextEventMatchingMask_untilDate_inMode_dequeue_(2**64 - 1, K.NSDate.dateWithTimeIntervalSinceNow_(.1), 'kCFRunLoopDefaultMode', True)
    if e: a.sendEvent_(e)
print('ok after', round(time.time() - t, 2), flush=True)
"""
QT = """
import time
from PySide6.QtWidgets import *
from PySide6.QtCore import Qt, QTimer
a = QApplication([]); w = QWidget(); QLineEdit('test', w); w.resize(400, 100)
if BOX:
    w.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool); w.setAttribute(Qt.WA_TranslucentBackground)
t = time.time(); w.show(); print('shown after', round(time.time() - t, 2), flush=True)
QTimer.singleShot(3000, a.quit); a.exec(); print('ok after', round(time.time() - t, 2), flush=True)
"""
KINDS = {"macOS window": PLAIN.replace("ALERT", "False"), "macOS window with a question": PLAIN.replace("ALERT", "True"), "Qt window": QT.replace("BOX", "False"), "Qt box like Veronica": QT.replace("BOX", "True")}


def sample(pid):
    text = subprocess.run(["/usr/bin/sample", str(pid), "2", "-mayDie"], capture_output=True, text=True, timeout=60).stdout
    main = text[text.find("Call graph"):].split("Thread_")[1:2]
    lines = [re.sub(r"\s*\[0x.*", "", x) for x in (main[0] if main else text[:3000]).splitlines()]
    return "\n".join(lines[-45:])


print(subprocess.run("uptime; sysctl -n hw.ncpu; system_profiler SPDisplaysDataType | head -30; ps -Aro pcpu,comm | head -8", shell=True, capture_output=True, text=True).stdout)
for round_ in (1, 2):
    for name, code in KINDS.items():
        with tempfile.TemporaryFile("w+") as f:
            p = subprocess.Popen([sys.executable, "-c", code], stdout=f, stderr=f)
            try:
                p.wait(25)
            except subprocess.TimeoutExpired:
                print(f"{round_} {name}: HANGS\n{sample(p.pid)}")
                p.kill()
                p.wait()
            f.seek(0)
            print(f"{round_} {name}: end {p.returncode}:", f.read()[-600:].replace("\n", " | "), flush=True)
print(subprocess.run("ps -Aro pcpu,comm | head -8; ls -t ~/Library/Logs/DiagnosticReports /Library/Logs/DiagnosticReports 2>/dev/null | head", shell=True, capture_output=True, text=True).stdout)
