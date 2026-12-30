"""The 12 settings of setting.get and setting.set. Only ctypes.
    read(name)          True or False. NoDevice: this PC does not have it. OSError: can't say
    switch(name, on)    only wifi, bluetooth, hotspot and microphone: for these Windows has a documented function. False: Windows said no
The other 8 have no documented function for a normal program: the user switches them on the page of Windows. Reading needs a registry value of Windows
for airplane mode, camera, location, night light and touchpad. These values are not documented: only a known form counts, else it is "can't say"."""
import ctypes, winreg
from contextlib import contextmanager
from ctypes import wintypes as w
import win
from win import _finish, _get, guid, method, ole32, release

WIFI, BLUETOOTH = 1, 3
CONSENT = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore" + "\\"
NIGHT = r"Software\Microsoft\Windows\CurrentVersion\CloudStore\Store\DefaultAccount\Current\default$windows.data.bluelightreduction.bluelightreductionstate\windows.data.bluelightreduction.bluelightreductionstate"


class NoDevice(Exception):
    pass


# ---- WinRT ----
@contextmanager
def winrt():
    ok = ole32.CoInitializeEx(None, 0) >= 0
    try:
        yield
    finally:
        if ok:
            ole32.CoUninitialize()


def maker(name, interface):
    base, text, out = ctypes.WinDLL("combase"), ctypes.c_void_p(), ctypes.c_void_p()
    base.WindowsDeleteString.argtypes, base.RoGetActivationFactory.argtypes = [ctypes.c_void_p], [ctypes.c_void_p] * 3
    base.WindowsCreateString(name, len(name), ctypes.byref(text))
    code = base.RoGetActivationFactory(text, ctypes.byref(guid(interface)), ctypes.byref(out))
    base.WindowsDeleteString(text)
    if code:
        raise OSError(f"{name}: {code & 0xFFFFFFFF:08X}")
    return out


# ---- Wi-Fi and Bluetooth: Windows.Devices.Radios ----
@contextmanager
def radios(kind):
    """The radios of this kind: [(radio, state)]. state 1 on, 2 off, 3 switched off by a key or by Windows"""
    with winrt():
        keep = [maker("Windows.Devices.Radios.Radio", "{5FB6A12E-67CB-46AE-AAE9-65919F86EFF4}")]
        try:
            every = _finish(_get(keep[0], 6), ctypes.c_void_p)
            keep.append(every)
            mine = []
            for i in range(_get(every, 7, w.UINT).value):
                x = ctypes.c_void_p()
                method(every, 6, w.UINT, ctypes.c_void_p)(i, ctypes.byref(x))
                keep.append(x)
                if _get(x, 11, ctypes.c_int).value == kind:
                    mine.append((x, _get(x, 9, ctypes.c_int).value))
            if not mine:
                raise NoDevice
            yield keep[0], mine
        finally:
            release(*keep)


def _radio_on(kind):
    with radios(kind) as (_, mine):
        if any(state == 0 for _, state in mine) and not any(state == 1 for _, state in mine):
            raise OSError("Windows does not know it")
        return any(state == 1 for _, state in mine)


def _radio(kind, on):
    with radios(kind) as (make, mine):
        if _finish(_get(make, 9), ctypes.c_int).value != 1:  # may this program switch radios?
            return False
        out = True
        for x, state in mine:
            if (state == 1) != on:
                op = ctypes.c_void_p()
                method(x, 6, ctypes.c_int, ctypes.c_void_p)(1 if on else 2, ctypes.byref(op))
                out = _finish(op, ctypes.c_int, 12).value == 1 and out
        return out


# ---- hotspot: Windows.Networking.NetworkOperators ----
@contextmanager
def tethering():
    """The manager for the connection that gives the internet, or None if there is no internet"""
    with winrt():
        keep = [maker("Windows.Networking.Connectivity.NetworkInformation", "{5074F851-950D-4165-9C15-365619481EEA}")]
        try:
            profile = _get(keep[0], 7)
            if not profile:
                yield None
                return
            keep += [profile, maker("Windows.Networking.NetworkOperators.NetworkOperatorTetheringManager", "{5B235412-35F0-49E7-9B08-16D278FBAA42}")]
            can, out = ctypes.c_int(), ctypes.c_void_p()
            method(keep[2], 6, ctypes.c_void_p, ctypes.c_void_p)(profile, ctypes.byref(can))
            if can.value == 2:
                raise NoDevice
            if can.value:
                yield None
                return
            method(keep[2], 7, ctypes.c_void_p, ctypes.c_void_p)(profile, ctypes.byref(out))
            keep.append(out)
            yield out
        finally:
            release(*keep)


def _hotspot_on():
    with tethering() as x:
        state = _get(x, 8, ctypes.c_int).value if x else 0
        if state not in (1, 2):
            raise OSError("Windows does not know it")
        return state == 1


def _hotspot(on):
    with tethering() as x:
        if not x:
            return False
        result = _finish(_get(x, 11 if on else 12), ctypes.c_void_p, 15)
        try:
            return _get(result, 6, ctypes.c_int).value == 0
        finally:
            release(result)


# ---- microphone: the mute of the sound device ----
def _microphones(do):
    """For the microphone of normal programs and the one for calls. Often the same"""
    out = []
    for role in (0, 2):
        try:
            with win.speaker(1, role) as x:
                out.append(do(x))
        except OSError as e:
            if e.winerror != -2147023728 and "no sound" not in str(e):
                raise
    if not out:
        raise NoDevice
    return out


def _microphone_on():
    return not all(_microphones(lambda x: _get(x, 15, w.BOOL).value))


def _microphone(on):
    _microphones(lambda x: method(x, 14, w.BOOL, ctypes.c_void_p)(not on, None))
    return True


# ---- only reading ----
def _value(root, path, name):
    with winreg.OpenKey(root, path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
        return winreg.QueryValueEx(k, name)[0]


def _known(value, on, off):
    if value not in (on, off):
        raise OSError("a value that I don't know")
    return value == on


def _allowed(name):
    """Camera and location: for the whole PC and for this user"""
    return all([_known(_value(root, CONSENT + name, "Value"), "Allow", "Deny") for root in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER)])


def night(data):
    """The saved state of the night light. Two parts, each begins with 43 42 01 00. On: the second part has 10 00 at its start"""
    parts = bytes(data).split(b"CB\x01\x00")
    if len(parts) != 3 or parts[0] or not (parts[2].startswith(b"\xd0\x0a\x02") or parts[2].startswith(b"\x10\x00\xd0\x0a\x02")):
        raise OSError("a form that I don't know")
    return parts[2].startswith(b"\x10\x00")


def _quiet():
    """ToastNotificationManagerForUser.NotificationMode, Windows 11 22H2 and later"""
    with winrt():
        keep = [maker("Windows.UI.Notifications.ToastNotificationManager", "{D6F5F569-D40D-407C-8989-88CAB42CFD14}")]
        try:
            keep.append(_get(keep[0], 6))
            x = ctypes.c_void_p()
            method(keep[1], 0, ctypes.c_void_p, ctypes.c_void_p)(ctypes.byref(guid("{3EFCB176-6CC1-56DC-973B-251F7AACB1C5}")), ctypes.byref(x))
            keep.append(x)
            return _get(x, 6, ctypes.c_int).value != 0
        finally:
            release(*keep)


def _saver():
    p = win.POWER()
    if not win.kernel32.GetSystemPowerStatus(ctypes.byref(p)):
        raise ctypes.WinError(ctypes.get_last_error())
    if p.flag != 255 and p.flag & 128:
        raise NoDevice
    return p.saver == 1


def _touchpad():
    return _known(_value(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\PrecisionTouchPad\Status", "Enabled"), 1, 0)


READ = {"wifi": lambda: _radio_on(WIFI), "bluetooth": lambda: _radio_on(BLUETOOTH), "hotspot": _hotspot_on, "microphone": _microphone_on, "camera": lambda: _allowed("webcam"), "location": lambda: _allowed("location"),
        "airplane_mode": lambda: _known(_value(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\RadioManagement\SystemRadioState", ""), 1, 0), "battery_saver": _saver, "do_not_disturb": _quiet, "touchpad": _touchpad,
        "dark_mode": lambda: _known(_value(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize", "AppsUseLightTheme"), 0, 1), "night_light": lambda: night(_value(winreg.HKEY_CURRENT_USER, NIGHT, "Data"))}
SWITCH = {"wifi": lambda on: _radio(WIFI, on), "bluetooth": lambda on: _radio(BLUETOOTH, on), "hotspot": _hotspot, "microphone": _microphone}


def read(name):
    return READ[name]()


def switch(name, on):
    try:
        return SWITCH[name](on)
    except NoDevice:
        raise
    except OSError:                                         # the caller looks if it has changed
        return False
