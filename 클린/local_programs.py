"""이 컴퓨터에 이미 깔린 프로그램을 찾아서 쓴다(판을 정해 두지 않음).

사용자가 정한 것(2026-12-07): 파이썬·패키지·프로그램의 판을 강제하지 말고, 컴퓨터에 있는 걸 알아서 가져다 쓴다.
  - 브라우저: 깔린 크롬 → 엣지 → (둘 다 없을 때만) 설치 파일이 받아 둔 playwright 크로미움
  - 화면 글자 읽기(OCR): PATH에 tesseract가 없어도, 흔히 깔리는 자리(Program Files 등)에서 찾아 쓴다
"""
import os
import shutil

# playwright가 아는 '컴퓨터에 깔린 브라우저' 이름(앞에서부터 해 봄). None = playwright가 받아 둔 크로미움
BROWSER_CHANNELS = ("chrome", "msedge", None)
_KO = {"chrome": "크롬", "msedge": "엣지", None: "크로미움(playwright)"}

_TESSERACT_PLACES = (
    r"%ProgramFiles%\Tesseract-OCR\tesseract.exe",
    r"%ProgramFiles(x86)%\Tesseract-OCR\tesseract.exe",
    r"%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe",
    r"%LOCALAPPDATA%\Tesseract-OCR\tesseract.exe",
    "/opt/homebrew/bin/tesseract",
    "/usr/local/bin/tesseract",
    "/usr/bin/tesseract",
)

found = {"browser": None, "tesseract": None}     # 찾아 쓴 것(진단·화면 표시용)


def launch_browser(pw, headless=False, args=None):
    """컴퓨터에 깔린 브라우저로 띄운다(크롬 → 엣지 → 받아 둔 크로미움). 창을 못 띄우면 창 없이(headless)라도.
    다 안 되면 무엇이 왜 안 됐는지 담아 RuntimeError."""
    tries = [(headless, list(args or []))]
    if not headless:
        tries.append((True, []))
    errors = []
    for channel in BROWSER_CHANNELS:
        for hl, a in tries:
            kw = {"headless": hl, "args": a}
            if channel:
                kw["channel"] = channel
            try:
                browser = pw.chromium.launch(**kw)
            except Exception as e:
                errors.append(f"{_KO[channel]}: {type(e).__name__}")
                continue
            found["browser"] = _KO[channel]
            return browser
    raise RuntimeError("브라우저를 못 띄움(크롬·엣지 없음, 받아 둔 크로미움도 없음) — " + "; ".join(errors[:6]))


def tesseract():
    """tesseract(글자 읽기) 본체 자리. PATH에 없으면 흔히 깔리는 자리에서 찾고, 찾으면 pytesseract가 그걸 쓰게 한다.
    못 찾으면 None."""
    path = shutil.which("tesseract")
    if not path:
        for place in _TESSERACT_PLACES:
            p = os.path.expandvars(place)
            if "%" not in p and os.path.isfile(p):
                path = p
                break
    if path:
        try:
            import pytesseract
            pytesseract.pytesseract.tesseract_cmd = path
        except Exception:
            pass
    found["tesseract"] = path
    return path


def browsers_dir(here):
    """설치 파일이 크롬·엣지가 없어서 따로 받아 둔 크로미움 폴더(있을 때만). 없으면 None — playwright 기본 자리를 쓴다."""
    d = os.path.join(here, "programs", "browsers")
    return d if os.path.isdir(d) else None
