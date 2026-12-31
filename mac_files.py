"""The parts of file_index.py that are different on a Mac: disks, hidden files, and how macOS tells about changes"""
import os, stat, threading
from pathlib import Path

LIBRARIES = {".photoslibrary", ".photolibrary", ".musiclibrary", ".tvlibrary", ".aplibrary", ".imovielibrary", ".theater", ".fcpbundle", ".migratedphotolibrary", ".backupdb", ".backupbundle", ".photosasset", ".lrdata", ".lrlibrary"}
PACKAGES = LIBRARIES | {".app", ".bundle", ".framework", ".plugin", ".kext", ".xpc", ".appex", ".prefpane", ".saver", ".workflow", ".action", ".scptd", ".sparsebundle", ".pkg", ".mpkg", ".logicx", ".band", ".pages", ".numbers", ".key", ".rtfd", ".download",
                        ".xcodeproj", ".xcworkspace", ".playground", ".imovieproject", ".wdgt", ".vmwarevm", ".pvm", ".utm"}          # folders that the Finder shows as one thing
HOME = os.path.realpath(Path.home())
HIDDEN = stat.UF_HIDDEN | getattr(stat, "SF_RESTRICTED", 0x80000)


def _value(path, key):
    from Foundation import NSURL
    good, value, _ = NSURL.fileURLWithPath_(path).getResourceValue_forKey_error_(None, key, None)
    return value if good else None


def cut(path):
    """(the root of its disk, the rest). A root ends with "/" """
    parts = path.split("/")
    if parts[1:2] == ["Volumes"] and len(parts) > 2 and parts[2]:
        root = f"/Volumes/{parts[2]}/"
        return root, path[len(root):]
    return "/", path[1:]


def drives():
    """The roots of all disks, without network"""
    from Foundation import NSURLVolumeIsLocalKey
    out = ["/"]
    try:
        names = sorted(os.listdir("/Volumes"))
    except OSError:
        names = []
    for n in names:
        p = "/Volumes/" + n
        if not n.startswith(".") and not os.path.islink(p) and os.path.ismount(p) and _value(p, NSURLVolumeIsLocalKey):
            out.append(p + "/")
    return out


def starts():
    """What the index reads: the user's own folder and the other disks. Never the system and the programs"""
    return [HOME, *drives()[1:]]


def drive_number(root):
    from Foundation import NSURLVolumeNameKey, NSURLVolumeTotalCapacityKey, NSURLVolumeUUIDStringKey
    if root != "/" and not os.path.ismount(root):
        return None
    return str(_value(root, NSURLVolumeUUIDStringKey) or f"{_value(root, NSURLVolumeNameKey)} {_value(root, NSURLVolumeTotalCapacityKey)}")


def disk_name(path):
    """The fixed name of the disk on which this is, or None"""
    from Foundation import NSURLVolumeUUIDStringKey
    x = _value(str(path), NSURLVolumeUUIDStringKey)
    return str(x) if x else None


def is_usb(root):
    return root != "/"


def hidden(name, s):
    return bool(s.st_flags & HIDDEN) or name.startswith((".", "~$")) or stat.S_ISLNK(s.st_mode)


class Watch(threading.Thread):
    """FSEvents: macOS tells what is different below a folder. It only puts names into the queue"""

    def __init__(self, start, news):
        super().__init__(daemon=True)
        self.start_folder, self.news, self.good = start, news, True

    def run(self):
        import FSEvents as F
        from Foundation import CFRunLoopGetCurrent, CFRunLoopRun, kCFRunLoopDefaultMode
        start = self.start_folder

        def tell(stream, info, n, paths, flags, ids):
            for path, flag in zip(paths, flags):
                path = os.fsdecode(path)
                if flag & (F.kFSEventStreamEventFlagMustScanSubDirs | F.kFSEventStreamEventFlagRootChanged):
                    self.news.put(("all", start))
                elif not any(p.startswith((".", "~$")) for p in os.path.relpath(path, start).split("/")) and not os.path.relpath(path, start).startswith("Library/"):
                    self.news.put((1 if flag & (F.kFSEventStreamEventFlagItemCreated | F.kFSEventStreamEventFlagItemRenamed) else 3, path))
        stream = F.FSEventStreamCreate(None, tell, None, [start], F.kFSEventStreamEventIdSinceNow, 0.2, F.kFSEventStreamCreateFlagFileEvents | F.kFSEventStreamCreateFlagWatchRoot)
        F.FSEventStreamScheduleWithRunLoop(stream, CFRunLoopGetCurrent(), kCFRunLoopDefaultMode)
        if not F.FSEventStreamStart(stream):
            self.good = False
            self.news.put(("lost", start))
            return
        CFRunLoopRun()
