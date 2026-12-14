"""录音时把系统所有声音先掐掉 —— 录进来的只有人说话，没有 BGM、没有提示音。

Windows 上"系统静音"只有一条正规路子：Core Audio 的 IAudioEndpointVolume。
这里用 comtypes 直接调（uiautomation 本来就依赖 comtypes，不用再装 pycaw），
拿不到默认播放设备（远程桌面、无声卡）就安静地返回 False，录音照常进行。
"""

import ctypes
from ctypes import POINTER, byref, c_float, c_int, c_uint, c_ulong, c_void_p, c_wchar_p

try:
    from comtypes import CLSCTX_ALL, COMMETHOD, GUID, HRESULT, IUnknown, CoCreateInstance
except Exception:                       # 没 comtypes：整个功能降级
    CoCreateInstance = None

CLSID_MMDeviceEnumerator = "{BCDE0395-E52F-467C-8E3D-C4579291692E}"
IID_IAudioEndpointVolume = "{5CDF2C82-841E-4546-9722-0CF74078229A}"

# 设备流向 / 角色：eRender=0（放音设备），eMultimedia=1
_E_RENDER = 0
_E_MULTIMEDIA = 1


if CoCreateInstance is not None:

    class IAudioEndpointVolume(IUnknown):
        _iid_ = GUID(IID_IAudioEndpointVolume)
        _methods_ = [
            COMMETHOD([], HRESULT, "RegisterControlChangeNotify",
                      (["in"], c_void_p, "pNotify")),
            COMMETHOD([], HRESULT, "UnregisterControlChangeNotify",
                      (["in"], c_void_p, "pNotify")),
            COMMETHOD([], HRESULT, "GetChannelCount",
                      (["out"], POINTER(c_uint), "pnChannelCount")),
            COMMETHOD([], HRESULT, "SetMasterVolumeLevel",
                      (["in"], c_float, "fLevelDB"),
                      (["in"], c_void_p, "pguidEventContext")),
            COMMETHOD([], HRESULT, "SetMasterVolumeLevelScalar",
                      (["in"], c_float, "fLevel"),
                      (["in"], c_void_p, "pguidEventContext")),
            COMMETHOD([], HRESULT, "GetMasterVolumeLevel",
                      (["out"], POINTER(c_float), "pfLevelDB")),
            COMMETHOD([], HRESULT, "GetMasterVolumeLevelScalar",
                      (["out"], POINTER(c_float), "pfLevel")),
            COMMETHOD([], HRESULT, "SetChannelVolumeLevel",
                      (["in"], c_uint, "nChannel"),
                      (["in"], c_float, "fLevelDB"),
                      (["in"], c_void_p, "pguidEventContext")),
            COMMETHOD([], HRESULT, "SetChannelVolumeLevelScalar",
                      (["in"], c_uint, "nChannel"),
                      (["in"], c_float, "fLevel"),
                      (["in"], c_void_p, "pguidEventContext")),
            COMMETHOD([], HRESULT, "GetChannelVolumeLevel",
                      (["in"], c_uint, "nChannel"),
                      (["out"], POINTER(c_float), "pfLevelDB")),
            COMMETHOD([], HRESULT, "GetChannelVolumeLevelScalar",
                      (["in"], c_uint, "nChannel"),
                      (["out"], POINTER(c_float), "pfLevel")),
            COMMETHOD([], HRESULT, "SetMute",
                      (["in"], c_int, "bMute"),
                      (["in"], c_void_p, "pguidEventContext")),
            COMMETHOD([], HRESULT, "GetMute",
                      (["out"], POINTER(c_int), "pbMute")),
            COMMETHOD([], HRESULT, "SetVolumeStepInfo",
                      (["in"], c_uint, "nStep"),
                      (["in"], c_uint, "nStepCount")),
            COMMETHOD([], HRESULT, "GetVolumeStepInfo",
                      (["out"], POINTER(c_uint), "pnStep"),
                      (["out"], POINTER(c_uint), "pnStepCount")),
            COMMETHOD([], HRESULT, "VolumeStepUp",
                      (["in"], c_void_p, "pguidEventContext")),
            COMMETHOD([], HRESULT, "VolumeStepDown",
                      (["in"], c_void_p, "pguidEventContext")),
            COMMETHOD([], HRESULT, "QueryHardwareSupport",
                      (["out"], POINTER(c_ulong), "pdwHardwareSupportMask")),
            COMMETHOD([], HRESULT, "GetVolumeRange",
                      (["out"], POINTER(c_float), "pfMin"),
                      (["out"], POINTER(c_float), "pfMax"),
                      (["out"], POINTER(c_float), "pfInc")),
        ]

    class IMMDevice(IUnknown):
        _iid_ = GUID("{D666063F-1587-4E43-81F1-B948E807363F}")
        _methods_ = [
            COMMETHOD([], HRESULT, "Activate",
                      (["in"], POINTER(GUID), "iid"),
                      (["in"], c_ulong, "dwClsCtx"),
                      (["in"], c_void_p, "pActivationParams"),
                      (["out"], POINTER(POINTER(IAudioEndpointVolume)), "ppInterface")),
            COMMETHOD([], HRESULT, "OpenPropertyStore",
                      (["in"], c_ulong, "stgmAccess"),
                      (["out"], POINTER(POINTER(IUnknown)), "ppProperties")),
            COMMETHOD([], HRESULT, "GetId",
                      (["out"], POINTER(c_wchar_p), "ppstrId")),
            COMMETHOD([], HRESULT, "GetState",
                      (["out"], POINTER(c_ulong), "pdwState")),
        ]

    class IMMDeviceEnumerator(IUnknown):
        _iid_ = GUID("{A95664D2-9614-4F35-A746-DE8DB63617E6}")
        _methods_ = [
            COMMETHOD([], HRESULT, "EnumAudioEndpoints",
                      (["in"], c_int, "dataFlow"),
                      (["in"], c_ulong, "dwStateMask"),
                      (["out"], POINTER(POINTER(IUnknown)), "ppDevices")),
            COMMETHOD([], HRESULT, "GetDefaultAudioEndpoint",
                      (["in"], c_int, "dataFlow"),
                      (["in"], c_int, "role"),
                      (["out"], POINTER(POINTER(IMMDevice)), "ppEndpoint")),
            COMMETHOD([], HRESULT, "GetDevice",
                      (["in"], c_wchar_p, "pwstrId"),
                      (["out"], POINTER(POINTER(IMMDevice)), "ppDevice")),
            COMMETHOD([], HRESULT, "RegisterEndpointNotificationCallback",
                      (["in"], c_void_p, "pClient")),
            COMMETHOD([], HRESULT, "UnregisterEndpointNotificationCallback",
                      (["in"], c_void_p, "pClient")),
        ]


def _default_volume():
    """拿到默认播放设备的音量接口；拿不到返回 None"""
    if CoCreateInstance is None:
        return None
    enum = CoCreateInstance(GUID(CLSID_MMDeviceEnumerator),
                            interface=IMMDeviceEnumerator, clsctx=CLSCTX_ALL)
    dev = enum.GetDefaultAudioEndpoint(_E_RENDER, _E_MULTIMEDIA)
    iid = GUID(IID_IAudioEndpointVolume)
    return dev.Activate(byref(iid), CLSCTX_ALL, None)


class SysMuter:
    """录音开始静音整个系统，录完恢复成原来的样子（原本就静音就不动）

    接口每次现取现用：静音在主线程、恢复在录音线程，跨线程拿着同一个
    COM 指针容易炸，重取一次也就几毫秒。
    """

    def __init__(self):
        self._was_muted = None
        self.on = False

    @staticmethod
    def _open():
        try:
            import comtypes
            comtypes.CoInitialize()       # 已经初始化过会返回 S_FALSE，不报错
        except Exception:
            pass
        try:
            return _default_volume()
        except Exception:
            return None

    def mute(self):
        vol = self._open()
        if vol is None:
            return False
        try:
            self._was_muted = bool(vol.GetMute())
            if not self._was_muted:
                vol.SetMute(1, None)
            self.on = True
            return True
        except Exception:
            self.on = False
            return False

    def restore(self):
        if not self.on:
            return False
        self.on = False
        if self._was_muted:               # 原本就静音：别给人打开
            return True
        vol = self._open()
        if vol is None:
            return False
        try:
            vol.SetMute(0, None)
            return True
        except Exception:
            return False
