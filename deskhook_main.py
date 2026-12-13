"""Deskhook 시작 파일.

  Deskhook.exe                         창 열기 (이미 켜져 있으면 그 창을 앞으로)
  Deskhook.exe --tray                  창 없이 트레이로 (Windows 시작 때)
  Deskhook.exe --selftest              자체 점검 (빌드·자동 업데이트)
  Deskhook.exe --finish-update <폴더> <pid>   자동 업데이트 마무리
"""
import sys


def main() -> int:
    argv = sys.argv[1:]
    if argv[:1] == ["--selftest"]:
        from deskhook_app.selftest import run
        return run()
    if argv[:1] == ["--finish-update"] and len(argv) >= 3:
        from deskhook_app.updater import finish_update
        return finish_update(argv[1], argv[2])
    from deskhook_app.app import run_gui
    return run_gui(argv)


if __name__ == "__main__":
    sys.exit(main())
