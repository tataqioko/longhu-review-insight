from pathlib import Path
import sys

from PyInstaller.utils.hooks import collect_data_files, collect_submodules


sidecar_dir = Path(SPECPATH).resolve()
project_dir = sidecar_dir.parent
repository_media_root = project_dir / "mediacrawler"
media_root = repository_media_root if repository_media_root.is_dir() else project_dir.parent / "mediacrawler"
sys.path.insert(0, str(media_root))

datas = [
    (str(media_root / "libs"), "mediacrawler_runtime/libs"),
    (str(media_root / "media_platform" / "kuaishou" / "graphql"), "mediacrawler_runtime/media_platform/kuaishou/graphql"),
    (str(media_root / "docs" / "STZHONGS.TTF"), "mediacrawler_runtime/docs"),
    (str(media_root / "docs" / "hit_stopwords.txt"), "mediacrawler_runtime/docs"),
    (str(media_root / "LICENSE"), "mediacrawler_runtime"),
]
binaries = []
hiddenimports = []

for package in ("base", "cache", "cmd_arg", "config", "database", "media_platform", "model", "proxy", "store", "tools", "var"):
    hiddenimports.extend(collect_submodules(package))

for package in ("jieba", "snownlp", "fastembed", "onnxruntime", "tokenizers"):
    datas.extend(collect_data_files(package))

for package in ("fastembed", "onnxruntime", "tokenizers"):
    hiddenimports.extend(collect_submodules(package))

a = Analysis(
    [str(sidecar_dir / "crawler_sidecar.py")],
    pathex=[str(media_root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=sorted(set(hiddenimports)),
    hookspath=[],
    hooksconfig={"matplotlib": {"backends": ["Agg"]}},
    runtime_hooks=[],
    excludes=["matplotlib.tests", "numpy.tests", "pandas.tests", "pytest", "test", "tests"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="crawler-backend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="backend",
)
