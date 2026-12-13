"""Schneide-Einstellungen pro Druckauftrag ueber das Windows-PrintTicket (prntvpt.dll).

Der Brother-Treiber bietet im Print Schema:
  brpsk:JobRollCutSheet (+ Parameter brpsk:JobCutSheetCount)  -> "Schnitt nach jedem N. Etikett"
  psk:JobRollCutAtEndOfJob                                   -> "Schnitt am Ende"
Wir bauen ein kleines PrintTicket, lassen Windows/den Treiber daraus eine DEVMODE erzeugen und
uebernehmen deren treiberspezifischen Teil (DriverData) in die DEVMODE des Druckauftrags.
"""
import ctypes
import logging
from ctypes import wintypes

log = logging.getLogger("etikettomat")

_prntvpt = ctypes.WinDLL("prntvpt")
_shlwapi = ctypes.WinDLL("shlwapi")
_oleaut = ctypes.WinDLL("oleaut32")

_prntvpt.PTOpenProvider.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p)]
_prntvpt.PTOpenProvider.restype = ctypes.HRESULT
_prntvpt.PTCloseProvider.argtypes = [ctypes.c_void_p]
_prntvpt.PTCloseProvider.restype = ctypes.HRESULT
_prntvpt.PTConvertPrintTicketToDevMode.argtypes = [
    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
    ctypes.POINTER(wintypes.ULONG), ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(ctypes.c_void_p)]
_prntvpt.PTConvertPrintTicketToDevMode.restype = ctypes.HRESULT
_prntvpt.PTReleaseMemory.argtypes = [ctypes.c_void_p]
_prntvpt.PTReleaseMemory.restype = ctypes.HRESULT
_shlwapi.SHCreateMemStream.argtypes = [ctypes.c_char_p, ctypes.c_uint]
_shlwapi.SHCreateMemStream.restype = ctypes.c_void_p
_oleaut.SysFreeString.argtypes = [ctypes.c_void_p]

K_USER_DEFAULT_DEVMODE = 0
K_PT_JOB_SCOPE = 2

TICKET = """<?xml version="1.0" encoding="UTF-8"?>
<psf:PrintTicket xmlns:psf="http://schemas.microsoft.com/windows/2003/08/printing/printschemaframework"
 xmlns:psk="http://schemas.microsoft.com/windows/2003/08/printing/printschemakeywords"
 xmlns:brpsk="http://schemas.brother.info/mfc/printing/2006/11/printschemakeywords"
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xmlns:xsd="http://www.w3.org/2001/XMLSchema" version="1">
 <psf:Feature name="brpsk:JobRollCutSheet"><psf:Option name="{cut_sheet}"/></psf:Feature>
 <psf:Feature name="psk:JobRollCutAtEndOfJob"><psf:Option name="{cut_end}"/></psf:Feature>
 <psf:ParameterInit name="brpsk:JobCutSheetCount"><psf:Value xsi:type="xsd:integer">{count}</psf:Value></psf:ParameterInit>
</psf:PrintTicket>"""


def _release(punk):
    vtbl = ctypes.cast(ctypes.cast(punk, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])(punk)


def devmode_bytes_with_cut(printer, cut_every, cut_at_end):
    """DEVMODE (Bytes) mit Schneide-Einstellungen. cut_every: 0 = nicht zwischen den Etiketten schneiden."""
    xml = TICKET.format(
        cut_sheet="brpsk:CutSheet" if cut_every else "psk:None",
        cut_end="psk:CutSheetAtStandardMediaSize" if cut_at_end else "psk:None",
        count=max(1, int(cut_every or 1))).encode("utf-8")
    prov = ctypes.c_void_p()
    _prntvpt.PTOpenProvider(printer, 1, ctypes.byref(prov))
    stream = _shlwapi.SHCreateMemStream(xml, len(xml))
    cb, pdm, err = wintypes.ULONG(), ctypes.c_void_p(), ctypes.c_void_p()
    try:
        _prntvpt.PTConvertPrintTicketToDevMode(prov, stream, K_USER_DEFAULT_DEVMODE, K_PT_JOB_SCOPE,
                                               ctypes.byref(cb), ctypes.byref(pdm), ctypes.byref(err))
        return ctypes.string_at(pdm, cb.value)
    finally:
        if pdm:
            _prntvpt.PTReleaseMemory(pdm)
        if err:
            _oleaut.SysFreeString(err)
        if stream:
            _release(stream)
        _prntvpt.PTCloseProvider(prov)


def driver_data(devmode_bytes):
    """Treiberspezifischer Teil einer DEVMODEW (nach dmSize Bytes, Laenge dmDriverExtra)."""
    size = int.from_bytes(devmode_bytes[68:70], "little")
    extra = int.from_bytes(devmode_bytes[70:72], "little")
    return devmode_bytes[size:size + extra]


def apply_cut(printer, dm, cut_every, cut_at_end):
    """Schneide-Einstellungen in eine PyDEVMODE uebernehmen. Gibt True bei Erfolg zurueck."""
    try:
        data = driver_data(devmode_bytes_with_cut(printer, cut_every, cut_at_end))
        if len(data) != len(dm.DriverData):
            log.warning("PrintTicket: DriverData-Laenge passt nicht (%d/%d)", len(data), len(dm.DriverData))
            return False
        dm.DriverData = data
        return True
    except OSError as e:
        log.warning("PrintTicket fuer Schneide-Einstellung fehlgeschlagen: %s", e)
        return False
