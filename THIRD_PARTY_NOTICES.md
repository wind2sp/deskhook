# Third-party notices

## Deskhook

Copyright (C) 2026 NINEROW partners Co., Ltd. (나인로우파트너스(주)) and Deskhook contributors · wind2sp@9rowpar.com

Deskhook is free software under the GNU General Public License, version 3 or later. See [LICENSE](LICENSE) and [NOTICE](NOTICE).
Everything in `deskhook_app/`, `deskhook_main.py`, `android/`, `assets/`, `website/`, `tools/` and `tests/` was written for Deskhook, except the parts listed below.
The auto-update module, the UI framework (theme, icons, dialogs) and the installer script are adapted from Zipsa and Hushpad (github.com/wind2sp/zipsa, github.com/wind2sp/hushpad, GPL-3.0-or-later, same copyright holder); the installer UI goes back to the Tauri 2.1.0 NSIS template (Apache-2.0 OR MIT, Copyright (c) 2017 - Present Tauri Programme within The Commons Conservancy).

The source code for each release is the Git tag of the same name (for example `v0.1.0`) at https://github.com/wind2sp/deskhook.

## Components distributed in the release builds

The Windows builds bundle the components below, unmodified. Full license texts are in the `licenses/` folder of each build and of this repository.

| Component | Version | License | License text | Source |
| --- | --- | --- | --- | --- |
| Qt for Python: PySide6, shiboken6 | 6.12.0 | LGPL-3.0-only | `licenses/LGPL-3.0.txt` + `LICENSE` | https://code.qt.io/cgit/pyside/pyside-setup.git (tag v6.12.0) |
| Qt libraries (Core, Gui, Widgets, Network) and plugins (platforms, styles, image formats) | 6.12.0 | LGPL-3.0-only | `licenses/LGPL-3.0.txt` | https://download.qt.io/official_releases/qt/6.12/6.12.0/ |
| Third-party code inside Qt (FreeType, libjpeg-turbo, libpng, zlib, PCRE2, HarfBuzz and others) | as shipped in Qt 6.12.0 | FreeType, IJG, libpng, zlib, BSD, MIT and similar | `licenses/Qt-third-party.txt` | Qt source above |
| aiohttp | 3.14.5 | Apache-2.0 AND MIT | `licenses/aiohttp-LICENSE.txt`, `licenses/aiohttp-vendor-llhttp-LICENSE` | https://github.com/aio-libs/aiohttp |
| multidict | 7.2.1 | Apache-2.0 | `licenses/multidict-LICENSE` | https://github.com/aio-libs/multidict |
| yarl | 1.25.1 | Apache-2.0 | `licenses/yarl-LICENSE`, `licenses/yarl-NOTICE` | https://github.com/aio-libs/yarl |
| frozenlist | 1.8.0 | Apache-2.0 | `licenses/frozenlist-LICENSE` | https://github.com/aio-libs/frozenlist |
| aiosignal | 1.4.0 | Apache 2.0 | `licenses/aiosignal-LICENSE` | https://github.com/aio-libs/aiosignal |
| propcache | 0.5.4 | Apache-2.0 | `licenses/propcache-LICENSE`, `licenses/propcache-NOTICE` | https://github.com/aio-libs/propcache |
| aiohappyeyeballs | 2.7.1 | PSF-2.0 | `licenses/aiohappyeyeballs-LICENSE` | https://github.com/aio-libs/aiohappyeyeballs |
| attrs | 26.1.0 | MIT | `licenses/attrs-LICENSE` | https://github.com/python-attrs/attrs |
| idna | 3.20 | BSD-3-Clause | `licenses/idna-LICENSE.md` | https://github.com/kjd/idna |
| Python runtime (with zlib, bzip2, liblzma, zstd, OpenSSL, libffi and others) | 3.13 | PSF-2.0 and the licenses in the file | `licenses/Python-PSF-2.0.txt`, `licenses/Python-incorporated-software.txt`, `licenses/libffi-MIT.txt`, `licenses/Apache-2.0.txt` | https://www.python.org/downloads/source/ |
| PyInstaller bootloader | 6.22.3 | GPL-2.0-or-later with the bootloader exception | `licenses/PyInstaller-COPYING.txt` | https://github.com/pyinstaller/pyinstaller |
| Microsoft Visual C++ runtime / Universal C Runtime | 14.x / 10.0 | Microsoft redistribution terms | — | https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist |

Not distributed: Pillow (build time only, draws the icons). The Android app (`android/`) is built separately; its own third-party components are listed in `android/THIRD_PARTY_NOTICES.md`.

### LGPL: replacing the libraries

Qt and PySide6/shiboken6 are shipped as separate files (shared libraries and Python packages in `_internal/`) that you may replace with your own modified builds of the same version. The complete corresponding source code is available at the links above; on request we also send it on a physical medium for no more than the cost of distribution (wind2sp@9rowpar.com, valid for three years from each release).
