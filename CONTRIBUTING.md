# Contributing

Thank you for helping. Bug reports, translations and small fixes are welcome.

- **Bugs:** open an issue with the PC and phone versions, what you did and what happened.
  For connection problems, say whether the phone and the PC are on the same Wi-Fi and whether other PCs in the group work.
- **Translations:** the PC app text is in `deskhook_app/locales/<lang>.json` (ko is the source; every file must have the same keys),
  the phone app text in `android/app/src/main/res/values*/strings.xml`.
- **Code:** PC app — Python 3.13+, PySide6, aiohttp (`deskhook_app/`); phone app — Kotlin (`android/`).
  The wire protocol is in `docs/PROTOCOL.md` and the multi-PC behaviour in `docs/MULTI_PC.md`; keep both sides in step.
  Run `python deskhook_main.py --selftest` and `python tests/test_multi_pc.py` before sending a pull request.

Contact: wind2sp@9rowpar.com
