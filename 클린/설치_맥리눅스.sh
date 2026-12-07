#!/bin/bash
echo "============================================"
echo "  AGI - 한 번에 설치 (맥/리눅스)"
echo "  컴퓨터에 있는 파이썬·패키지·크롬을 그대로 쓰고, 없는 것만 설치합니다(판 고정 없음)."
echo "============================================"
echo

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
INSTALL_DIR="${AGI_INSTALL_DIR:-$SCRIPT_DIR/programs}"
echo "프로그램 설치 경로: $INSTALL_DIR"
echo

# ── 1) 파이썬 확인, 없으면 자동 설치 ──
if ! command -v python3 &> /dev/null; then
  echo "[1/4] 파이썬이 없습니다. 자동 설치를 시도합니다..."
  if [[ "$OSTYPE" == "darwin"* ]]; then
    # 맥: brew
    if command -v brew &> /dev/null; then
      brew install python
    else
      echo "[!] Homebrew가 없습니다. 먼저 설치하세요:"
      echo '    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
      echo "    그 다음 이 파일을 다시 실행하세요."
      exit 1
    fi
  else
    # 리눅스: apt
    if command -v apt &> /dev/null; then
      sudo apt update && sudo apt install -y python3 python3-pip
    else
      echo "[!] apt가 없습니다. 배포판에 맞게 python3 python3-pip 를 설치 후 다시 실행하세요."
      exit 1
    fi
  fi
fi

if ! command -v python3 &> /dev/null; then
  echo "[!] 파이썬 설치에 실패했습니다. 수동 설치 후 다시 실행하세요."
  exit 1
fi
echo "[1/4] 파이썬 확인됨: $(python3 --version)"

# ── 2) pip ──
echo "[2/4] pip 확인..."
python3 -m pip --version >/dev/null 2>&1 || python3 -m ensurepip --upgrade >/dev/null 2>&1

# ── 3) 패키지: 있는 건 그대로 두고, 없는 것만 설치(이 파이썬에 맞는 판을 pip가 고름) ──
echo "[3/4] 패키지 확인..."
need() {
  if python3 -c "import $1" >/dev/null 2>&1; then
    echo "    $2: 이미 있음 — 그대로 씀"
  else
    echo "    $2: 없음 — 설치"
    python3 -m pip install "$2" || echo "    [!] $2 설치 못 함 — 그 기능 없이 돌아갑니다"
  fi
}
need PIL Pillow
need numpy numpy
need playwright playwright
need pytesseract pytesseract
need kollocate kollocate
need pyautogui pyautogui
need pyperclip pyperclip
need pynput pynput

# ── 4) 브라우저: 컴퓨터에 깔린 크롬·엣지를 쓴다(없을 때만 playwright 크로미움을 받음) ──
echo "[4/4] 브라우저 확인..."
if [ -d "/Applications/Google Chrome.app" ] || [ -d "/Applications/Microsoft Edge.app" ] \
   || command -v google-chrome >/dev/null 2>&1 || command -v google-chrome-stable >/dev/null 2>&1 \
   || command -v microsoft-edge >/dev/null 2>&1 || command -v microsoft-edge-stable >/dev/null 2>&1; then
  echo "    컴퓨터에 크롬/엣지가 있음 — 그걸 씀(받을 것 없음)"
else
  echo "    크롬·엣지가 없음 — playwright 크로미움을 한 번 받음(조금 큽니다)"
  export PLAYWRIGHT_BROWSERS_PATH="$INSTALL_DIR/browsers"
  mkdir -p "$PLAYWRIGHT_BROWSERS_PATH"
  python3 -m playwright install chromium
fi

echo
echo "[+] (선택) 화면을 사람처럼 보기(OCR): Tesseract가 깔려 있으면 알아서 찾아 씀. 없으면:"
echo "    맥:    brew install tesseract tesseract-lang"
echo "    우분투: sudo apt install tesseract-ocr tesseract-ocr-kor"
echo
echo "============================================"
echo "  설치 끝!  실행:  python3 server.py"
echo "  브라우저에서  http://localhost:8000"
echo "  (처음 켤 때 사전 받느라 1~2분 걸립니다)"
echo "============================================"
echo "자세한 사용/검증 방법은 '검증_가이드.txt' 를 보세요."
