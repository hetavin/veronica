"""The switches of a Mac. macOS gives other programs only Wi-Fi. For all others Veronica opens the right page of System Settings, and the user switches it. She never guesses: what can't be read is "I can't see it".
    read(name) -> True, False or OSError      switch(name, on) -> did it work?      PAGES, WAYS: fixed addresses, no word of the user is in them"""
import re, subprocess
import mac

P = "x-apple.systempreferences:"
PRIVACY = P + "com.apple.settings.PrivacySecurity.extension"
PAGES = {"sound": P + "com.apple.Sound-Settings.extension", "display": P + "com.apple.Displays-Settings.extension", "network": P + "com.apple.Network-Settings.extension", "bluetooth": P + "com.apple.BluetoothSettings",
         "battery": P + "com.apple.Battery-Settings.extension", "printer": P + "com.apple.Print-Scan-Settings.extension", "apps": P + "com.apple.LoginItems-Settings.extension", "updates": P + "com.apple.Software-Update-Settings.extension", "privacy": PRIVACY,
         "date_time": P + "com.apple.Date-Time-Settings.extension", "language": P + "com.apple.Localization-Settings.extension", "keyboard": P + "com.apple.Keyboard-Settings.extension", "mouse": P + "com.apple.Mouse-Settings.extension", "storage": P + "com.apple.settings.Storage",
         "accounts": P + "com.apple.Users-Groups-Settings.extension", "wallpaper": P + "com.apple.Wallpaper-Settings.extension", "notifications": P + "com.apple.Notifications-Settings.extension", "microphone": PRIVACY + "?Privacy_Microphone", "camera": PRIVACY + "?Privacy_Camera",
         "power": P + "com.apple.Battery-Settings.extension"}
finish = lambda page: {"way": "you_finish", "how": page}
WAYS = {"wifi": {"way": "direct", "how": "networksetup", "otherwise": P + "com.apple.wifi-settings-extension"}, "bluetooth": finish(PAGES["bluetooth"]), "airplane_mode": finish(PAGES["network"]), "hotspot": finish(P + "com.apple.Sharing-Settings.extension"),
        "dark_mode": finish(P + "com.apple.Appearance-Settings.extension"), "night_light": finish(PAGES["display"]), "do_not_disturb": finish(P + "com.apple.Focus-Settings.extension"), "battery_saver": finish(PAGES["battery"]), "microphone": finish(PAGES["sound"]),
        "camera": finish(PAGES["camera"]), "location": finish(PRIVACY + "?Privacy_LocationServices"), "touchpad": finish(P + "com.apple.Trackpad-Settings.extension")}

# until macOS 12 the app was "System Preferences" and its pages had other names
O = P + "com.apple.preference"
OLD_PRIVACY = O + ".security"
OLD_PAGES = {"sound": O + ".sound", "display": O + ".displays", "network": O + ".network", "bluetooth": P + "com.apple.preferences.Bluetooth", "battery": O + ".battery", "power": O + ".battery", "printer": O + ".printfax", "apps": P + "com.apple.preferences.users", "updates": P + "com.apple.preferences.softwareupdate",
             "privacy": OLD_PRIVACY + "?Privacy", "date_time": O + ".datetime", "language": P + "com.apple.Localization", "keyboard": O + ".keyboard", "mouse": O + ".mouse", "storage": None, "accounts": P + "com.apple.preferences.users", "wallpaper": O + ".desktopscreeneffect",
             "notifications": O + ".notifications", "microphone": OLD_PRIVACY + "?Privacy_Microphone", "camera": OLD_PRIVACY + "?Privacy_Camera"}
OLD_WAYS = {"wifi": {"way": "direct", "how": "networksetup", "otherwise": O + ".network"}, "bluetooth": finish(OLD_PAGES["bluetooth"]), "airplane_mode": finish(O + ".network"), "hotspot": finish(P + "com.apple.preferences.sharing"),
            "dark_mode": finish(O + ".general"), "night_light": finish(O + ".displays"), "do_not_disturb": finish(O + ".notifications"), "battery_saver": finish(O + ".battery"), "microphone": finish(O + ".sound"),
            "camera": finish(OLD_PAGES["camera"]), "location": finish(OLD_PRIVACY + "?Privacy_LocationServices"), "touchpad": finish(O + ".trackpad")}
FIRST = P + "com.apple.systempreferences.GeneralSettings"
if mac.version() < 13:
    PAGES, WAYS, FIRST = OLD_PAGES, OLD_WAYS, O + ".general"


class NoDevice(Exception):
    pass


def _wifi():
    """The name of the Wi-Fi part, for example en0"""
    m = re.search(r"Hardware Port: (?:Wi-Fi|AirPort)\s+Device: (\w+)", mac.tool("/usr/sbin/networksetup", "-listallhardwareports"))
    if not m:
        raise NoDevice("wifi")
    return m[1]


def read(name):
    try:
        if name == "wifi":
            text = mac.tool("/usr/sbin/networksetup", "-getairportpower", _wifi())
            if ": On" in text or ": Off" in text:
                return ": On" in text
        if name == "bluetooth":                              # only reading: macOS lets no other program switch it
            m = re.search(r"\n\s+State: (On|Off)", mac.tool("/usr/sbin/system_profiler", "SPBluetoothDataType", seconds=8))
            if m:
                return m[1] == "On"
        if name == "dark_mode":                              # the entry is only there while it is dark
            r = subprocess.run(["/usr/bin/defaults", "read", "-g", "AppleInterfaceStyle"], capture_output=True, timeout=10, stdin=subprocess.DEVNULL)
            return r.stdout.strip() == b"Dark"
        if name == "microphone":
            level = mac._script("input volume of (get volume settings)")
            if level.isdigit():
                return int(level) > 0
    except subprocess.TimeoutExpired:
        pass
    raise OSError("macOS does not tell it")


def switch(name, on):
    if name != "wifi":
        return False
    try:
        mac.tool("/usr/sbin/networksetup", "-setairportpower", _wifi(), "on" if on else "off")
        return read(name) is on
    except (OSError, subprocess.TimeoutExpired):
        return False
