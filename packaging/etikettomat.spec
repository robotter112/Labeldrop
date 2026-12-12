# PyInstaller-Bauplan fuer Etikettomat.exe (Ordner-Variante: startet schneller und wird seltener von
# Virenscannern verdaechtigt als eine einzelne EXE). Aufruf ueber tools/build.py, nicht direkt.
import os

SRC = os.environ.get("ETK_SRC") or os.path.abspath(os.path.join(SPECPATH, ".."))
VERSION_FILE = os.environ.get("ETK_VERSION_FILE") or None

a = Analysis(
    [os.path.join(SRC, "Etikettomat.pyw")],
    pathex=[SRC],
    datas=[
        (os.path.join(SRC, "etikettomat", "ui"), os.path.join("etikettomat", "ui")),
        (os.path.join(SRC, "etikettomat.ico"), "."),
    ],
    # dynamisch geladen: Infobereich-Backend, beide Oberflaechen, Selbsttest
    hiddenimports=["pystray._win32", "etikettomat.app", "etikettomat.webui", "etikettomat.selftest"],
    # PyMuPDF 2.x zieht KI-Layout-Pakete mit, die Etikettomat nicht benutzt (sparen ~100 MB)
    excludes=["onnxruntime", "pymupdf4llm", "pymupdf_layout", "networkx", "matplotlib", "pandas", "scipy",
              "IPython", "pytest", "PyInstaller"],
    noarchive=False,
)
# ebenso deren Daten: Layout-Modelle (pymupdf/layout) und C-Entwicklungsdateien (pymupdf/mupdf-devel)
UNUSED = ("pymupdf/layout/", "pymupdf/mupdf-devel/")
a.datas = [d for d in a.datas if not d[0].replace("\\", "/").startswith(UNUSED)]
a.binaries = [b for b in a.binaries if not b[0].replace("\\", "/").startswith(UNUSED)]

# C++-Laufzeit immer aus Windows nehmen: PyInstaller greift sonst die erste im Suchpfad (z. B. eine alte
# MSVCP140.dll 14.16 aus einer Java-Installation) – neuere Bibliotheken (zxing-cpp) stuerzen damit ab.
SYS32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
VC_RUNTIME = {"msvcp140.dll", "msvcp140_1.dll", "msvcp140_2.dll", "msvcp140_atomic_wait.dll",
              "msvcp140_codecvt_ids.dll", "vcruntime140.dll", "vcruntime140_1.dll", "concrt140.dll"}
a.binaries = [(d, os.path.join(SYS32, os.path.basename(d))
               if os.path.basename(d).lower() in VC_RUNTIME and os.path.isfile(os.path.join(SYS32, os.path.basename(d)))
               else s, k) for d, s, k in a.binaries]

pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="Etikettomat",
    icon=os.path.join(SRC, "etikettomat.ico"),
    version=VERSION_FILE,
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Etikettomat", upx=False)
