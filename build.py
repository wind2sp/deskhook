"""앱 만들기:  python build.py
    Windows → dist\\Deskhook\\Deskhook.exe
    macOS   → dist/Deskhook.app   (서명·공증 없음)
그 뒤 만든 앱으로 --selftest를 돌려 점검한다."""
import hashlib
import os
import shutil
import subprocess
import zipfile
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
IS_MAC = sys.platform == "darwin"
SEP = os.pathsep   # --add-data 구분자: Windows ';' / macOS ':'
LEGAL = ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md")


def data(src: Path, dest: str) -> list[str]:
    return ["--add-data", f"{src}{SEP}{dest}"]


def zip_only() -> None:
    """--zip-only: 이미 만든 dist/Deskhook(예: 서명한 Deskhook.exe로 바꾼 뒤)를 다시 점검하고 zip만 새로 만든다."""
    exe = HERE / "dist" / "Deskhook" / "Deskhook.exe"
    r = subprocess.run([str(exe), "--selftest"], creationflags=NOWIN)
    print("selftest", "PASS" if r.returncode == 0 else f"FAIL ({r.returncode})")
    if r.returncode == 0:
        print(make_windows_zip())
    sys.exit(r.returncode)


def main():
    if "--zip-only" in sys.argv[1:]:
        zip_only()
    subprocess.run([sys.executable, str(HERE / "assets" / "make_icon.py")], check=True, creationflags=NOWIN)
    excludes = ["tkinter", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.Qt3DCore",
                "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtCharts", "PySide6.QtDataVisualization",
                "PySide6.QtPdf", "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtBluetooth", "PySide6.QtPositioning",
                "PySide6.QtLocation", "PySide6.QtSensors", "PySide6.QtSerialPort", "PySide6.QtWebSockets",
                "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtOpenGLWidgets", "PySide6.QtSvgWidgets",
                "PySide6.QtQuick3D", "PySide6.QtGraphs", "PySide6.QtSpatialAudio", "PySide6.QtTextToSpeech",
                "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.QtSvg", "PySide6.QtOpenGL", "PIL",
                "pytest"]
    icon = HERE / "assets" / ("app.icns" if IS_MAC else "app.ico")
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onedir",
           "--name", "Deskhook", "--icon", str(icon), "--collect-submodules", "aiohttp"]
    for n in ("app.ico", "app.png", "app_small.png") + (("app.icns",) if IS_MAC else ()):
        cmd += data(HERE / "assets" / n, "assets")
    cmd += data(HERE / "deskhook_app" / "locales", "deskhook_app/locales")     # 문구 목록 (ko·en·ja·zh)
    for n in LEGAL:                                                           # 라이선스 (앱 안에도, 서명 전에 넣음)
        cmd += data(HERE / n, ".")
    cmd += data(HERE / "licenses", "licenses")                                # 함께 배포하는 오픈소스의 라이선스 원문
    apk = HERE / "android" / "dist" / "Deskhook.apk"                       # 폰 앱 (PC가 같은 Wi-Fi로 내려줌)
    if apk.is_file():
        check_apk_version(apk)
        cmd += data(apk, "android")
    else:
        print("build: no android/dist/Deskhook.apk - building without the phone app")
    if IS_MAC:
        cmd += ["--osx-bundle-identifier", "com.ninerow.deskhook"]
    else:
        cmd += ["--version-file", str(write_version_file())]   # exe 속성: 제품·회사·버전·저작권
    for e in excludes:
        cmd += ["--exclude-module", e]
    cmd.append(str(HERE / "deskhook_main.py"))
    subprocess.run(cmd, check=True, cwd=HERE, creationflags=NOWIN)
    removed = prune(HERE / "dist" / ("Deskhook.app" if IS_MAC else "Deskhook"))
    print(f"pruned {removed} unused Qt files (virtual keyboard, QML/Quick, software OpenGL)")
    if IS_MAC:
        finish_mac_bundle(HERE / "dist" / "Deskhook.app")
    if IS_MAC:
        exe = HERE / "dist" / "Deskhook.app" / "Contents" / "MacOS" / "Deskhook"
    else:
        exe = HERE / "dist" / "Deskhook" / "Deskhook.exe"
    r = subprocess.run([str(exe), "--selftest"], creationflags=NOWIN)
    print("selftest", "PASS" if r.returncode == 0 else f"FAIL ({r.returncode})")
    if r.returncode == 0 and not IS_MAC:
        print(make_windows_zip())
    sys.exit(r.returncode)


def check_apk_version(apk: Path) -> None:
    """PC는 품은 폰 앱을 자기 버전(__version__)으로 알린다(폰 앱 자동 업데이트).
    APK의 versionName이 다르면 폰이 업데이트를 받아도 계속 '새 버전 있음'이 뜨므로 빌드를 멈춘다."""
    import re
    from deskhook_app import __version__
    gradle = (HERE / "android" / "app" / "build.gradle.kts").read_text("utf-8")
    m = re.search(r'versionName\s*=\s*"([^"]+)"', gradle)
    if not m or m.group(1) != __version__:
        sys.exit(f"build: android versionName {m and m.group(1)} != PC {__version__} - 두 앱 버전을 맞추세요")
    sdk = Path(os.environ.get("ANDROID_HOME") or r"E:\tools\android-sdk")
    tools = sorted((sdk / "build-tools").glob("*/aapt2.exe")) if (sdk / "build-tools").is_dir() else []
    if tools:
        out = subprocess.run([str(tools[-1]), "dump", "badging", str(apk)], capture_output=True, text=True,
                             creationflags=NOWIN).stdout
        m = re.search(r"versionName='([^']+)'", out)
        if not m or m.group(1) != __version__:
            sys.exit(f"build: {apk.name} versionName {m and m.group(1)} != PC {__version__} - 폰 앱을 다시 빌드하세요")
        print(f"build: phone app {m.group(1)} matches")


def write_version_file() -> Path:
    """Windows exe의 버전 정보(파일 속성 › 자세히). 코드 서명·Store가 제품 이름과 버전을 확인한다."""
    sys.path.insert(0, str(HERE))
    from deskhook_app import __version__
    nums = [int(x) for x in __version__.split(".")] + [0] * 4
    v = tuple(nums[:4])
    text = f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={v}, prodvers={v}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1,
                    subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('040904B0', [
      StringStruct('CompanyName', 'NINEROW partners Co., Ltd.'),
      StringStruct('FileDescription', 'Deskhook'),   # 작업 표시줄 우클릭·작업 관리자 이름 = 제품 이름만
      StringStruct('FileVersion', '{__version__}'),
      StringStruct('InternalName', 'Deskhook'),
      StringStruct('LegalCopyright', '(C) 2026 NINEROW partners Co., Ltd. and Deskhook contributors. GPL-3.0-or-later'),
      StringStruct('OriginalFilename', 'Deskhook.exe'),
      StringStruct('ProductName', 'Deskhook'),
      StringStruct('ProductVersion', '{__version__}')])]),
    VarFileInfo([VarStruct('Translation', [0x0409, 1200])])
  ]
)
"""
    out = HERE / "build" / "version_info.txt"
    out.parent.mkdir(exist_ok=True)
    out.write_text(text, "utf-8")
    return out


# 쓰지 않는데 PySide6가 끌어오는 것: Qt 가상 키보드(GPL 전용 구성요소), QML·Quick, Mesa 소프트웨어 OpenGL.
# 남는 파일 중 이것들을 불러오는 것이 없음을 확인했다(가져오기 표 검사).
PRUNE_PATTERNS = ("*VirtualKeyboard*", "*virtualkeyboard*", "Qt6Qml*", "Qt6Quick*", "QtQml*", "QtQuick*",
                  "opengl32sw.dll",
                  # 쓰지 않는 그림 형식·플랫폼·터치 플러그인 (배포물과 라이선스 목록을 줄임)
                  "*qtiff*", "*qtga*", "*qwbmp*", "*qicns*", "*qdirect2d*", "*qminimal*",
                  "*qtuiotouchplugin*",
                  # Qt 네트워크 TLS용 OpenSSL 사본 (폰브릿지는 Qt로 인터넷에 연결하지 않음 — 업데이트 확인은 Python urllib. Python의 libssl-3.dll은 남김)
                  "libssl-3-x64.dll", "libcrypto-3-x64.dll")
PRUNE_PLUGIN_DIRS = ("tls", "networkinformation", "platforminputcontexts")


def prune(root: Path) -> int:
    n = 0
    for plugins in [p for p in root.rglob("plugins") if p.is_dir()]:
        for d in PRUNE_PLUGIN_DIRS:
            if (plugins / d).is_dir():
                shutil.rmtree(plugins / d)
                n += 1
    for pat in PRUNE_PATTERNS:
        for f in sorted(root.rglob(pat), key=lambda x: -len(x.parts)):
            if f.is_symlink():          # macOS 번들의 Resources ↔ Frameworks 연결 (끊긴 연결도 지움)
                f.unlink()
                n += 1
                continue
            if not f.exists():
                continue
            if f.is_dir():
                shutil.rmtree(f)
            else:
                f.unlink()
            n += 1
    for plugins in [p for p in root.rglob("plugins") if p.is_dir()]:   # 비게 된 플러그인 폴더 정리
        for d in [d for d in plugins.iterdir() if d.is_dir() and not d.is_symlink() and not any(d.iterdir())]:
            d.rmdir()
    return n


def finish_mac_bundle(app: Path) -> None:
    """Info.plist에 버전을 적고, 파일을 바꿨으므로 임시 서명(ad-hoc)을 다시 한다."""
    import plistlib
    sys.path.insert(0, str(HERE))
    from deskhook_app import __version__
    pl = app / "Contents" / "Info.plist"
    info = plistlib.loads(pl.read_bytes())
    info.update({"CFBundleShortVersionString": __version__, "CFBundleVersion": __version__,
                 "CFBundleName": "Deskhook", "CFBundleDisplayName": "Deskhook",
                 "NSHumanReadableCopyright": "© 2026 NINEROW partners Co., Ltd. (나인로우파트너스(주)) and Deskhook "
                                             "contributors · GPL-3.0-or-later",
                 "LSApplicationCategoryType": "public.app-category.utilities",
                 "NSHighResolutionCapable": True})
    pl.write_bytes(plistlib.dumps(info))
    subprocess.run(["codesign", "--force", "--deep", "--sign", "-", str(app)], check=True)


def make_windows_zip() -> str:
    """배포용 zip: dist/Deskhook-win64.zip (이름에 버전을 넣지 않아 홈페이지 링크가 늘 최신을 가리킴).
    zip 안: Deskhook/Deskhook.exe, _internal/, LICENSE, NOTICE, THIRD_PARTY_NOTICES.md, licenses/"""
    app_dir = HERE / "dist" / "Deskhook"
    for n in LEGAL:
        shutil.copy2(HERE / n, app_dir / n)
    shutil.copytree(HERE / "licenses", app_dir / "licenses", dirs_exist_ok=True)
    out = HERE / "dist" / "Deskhook-win64.zip"
    tmp = out.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for f in sorted(app_dir.rglob("*")):
            if f.is_file():
                z.write(f, Path("Deskhook") / f.relative_to(app_dir))
    os.replace(tmp, out)
    h = hashlib.sha256(out.read_bytes()).hexdigest()
    (out.parent / (out.name + ".sha256")).write_text(h + "  " + out.name + "\n", "ascii")
    return f"zip {out} {out.stat().st_size / 1e6:.1f}MB sha256 {h}"


if __name__ == "__main__":
    main()
