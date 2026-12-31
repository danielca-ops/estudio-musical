"""Icono y nombre propios en la barra de tareas de Windows, también al anclar la app."""
import ctypes
import sys
import uuid
from ctypes import wintypes
from pathlib import Path

ID_APP = "EstudioMusical.App"
AQUI = Path(__file__).resolve().parent


class GUID(ctypes.Structure):
    _fields_ = [("b", ctypes.c_ubyte * 16)]

    def __init__(self, texto):
        super().__init__((ctypes.c_ubyte * 16)(*uuid.UUID(texto).bytes_le))


class PROPERTYKEY(ctypes.Structure):
    _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]


class PROPVARIANT(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_ushort), ("r", ctypes.c_ushort * 3), ("texto", ctypes.c_wchar_p), ("x", ctypes.c_void_p)]


def identificar_proceso():
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ID_APP)


def identificar_ventana(hwnd):
    """Dice a Windows qué icono, nombre y programa usar si la ventana se ancla."""
    ctypes.windll.ole32.CoInitialize(None)
    pedir = ctypes.windll.shell32.SHGetPropertyStoreForWindow
    pedir.argtypes = [wintypes.HWND, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    pedir.restype = ctypes.HRESULT
    almacen = ctypes.c_void_p()
    pedir(hwnd, ctypes.byref(GUID("886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99")), ctypes.byref(almacen))
    tabla = ctypes.cast(ctypes.cast(almacen, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    poner = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(tabla[6])
    soltar = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(tabla[2])
    pythonw = Path(sys.prefix) / "Scripts" / "pythonw.exe"
    try:
        for pid, texto in ((2, f'"{pythonw}" "{AQUI / "app.py"}"'),   # programa que abre
                           (4, "Estudio Musical"),                    # nombre
                           (3, f"{AQUI / 'icono.ico'},0"),            # icono
                           (5, ID_APP)):                              # identificador, siempre el último
            clave = PROPERTYKEY(GUID("9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3"), pid)
            valor = PROPVARIANT(vt=31, texto=texto)
            poner(almacen, ctypes.byref(clave), ctypes.byref(valor))
    finally:
        soltar(almacen)
