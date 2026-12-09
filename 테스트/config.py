# -*- coding: utf-8 -*-
"""
config.py — AGI 설정. 네가 직접 고치는 곳.
"""
import os

# ── 학습 데이터: AGI 폴더 안에 둔다(경로 지정 대상 아님) ──
# 아기가 배운 기억·캐시는 이 AGI 파일들과 같은 폴더 안에 저장된다.
HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(HERE, "agi_data")   # AGI 폴더 안. 건드리지 않아도 됨.

def data_path(name):
    p = os.path.join(DATA_DIR, name)
    os.makedirs(p, exist_ok=True)
    return p

# ── 기억 사본을 둘 곳(PC 밖: USB·외장 하드) ──
# USB·외장 하드 맨 위에 'AGI아기_백업' 폴더를 만들어 두면, 꽂혀 있을 때 알아서 찾아 복사한다(윈도우 D:~Z:).
# 다른 곳에 두고 싶으면 여기에 경로를 적는다.  예) BACKUP_FOLDERS = [r"E:\내백업"]
# 복사가 끝나면 뽑아 두는 게 안전하다(꽂혀 있으면 랜섬웨어가 같이 암호화할 수 있음).
BACKUP_FOLDERS = []

# ── 내려받은 파일 확인(VirusTotal) ──
# VirusTotal 무료 계정의 API 키. 아기가 진짜 화면에서 쓸 때 새로 내려받은 파일의 지문을 물어본다(파일은 안 올림).
# 키가 없으면 새 파일은 '확인 못 함'으로 두고 아기가 열지 않는다. 환경변수 VT_API_KEY로 넣어도 된다.
# 무료 API: 1분 4번·하루 500번, 상업용 금지.
VIRUSTOTAL_API_KEY = ""
# 지켜볼 내려받기 폴더. 비워 두면 사용자 폴더의 Downloads.
DOWNLOAD_FOLDERS = []

# ── 프로그램 설치 경로 (네가 지정) ──
# 이 AGI를 돌리는 데 필요한 '프로그램'(브라우저, OCR 등)이 깔릴 곳.
# 인스톨 파일이 이 경로에 설치한다. 원하는 경로로 바꿔라.
#   예) 윈도우:  r"D:\AGI_programs"     맥/리눅스: "/opt/agi_programs"
INSTALL_DIR = os.environ.get("AGI_INSTALL_DIR",
                             os.path.join(HERE, "programs"))

# playwright 브라우저가 깔릴 경로(이 경로로 환경변수 설정해 설치)
BROWSER_DIR = os.path.join(INSTALL_DIR, "browsers")

# ── 검색엔진 (여러 개 — 하나 막히면 다음으로) ──
SEARCH_ENGINES = ["google", "bing", "duckduckgo", "naver"]

# ── 인터넷 전체 읽기 (web_source.py) ──
# True면 위키백과만이 아니라 어느 사이트든 링크를 따라 읽는다(사이트마다 1초 이상 간격).
# False면 예전처럼 위키백과만 읽는다(computer_world.RealSource).
WEB_EVERYWHERE = True
# 처음 들어갈 주소들. 비워 두면 한국어 위키백과 대문에서 시작해 링크를 따라 다른 사이트로 넘어간다.
#   예) WEB_START_URLS = ["https://ko.wikipedia.org/wiki/위키백과:대문", "https://www.dongascience.com/"]
WEB_START_URLS = []
# 찾기(search)를 어떻게 할지: "wiki" = 위키백과 공개 검색 + 읽은 페이지에서 찾기(기본)
#   "browser" = browser_search.py로 검색엔진을 브라우저로 엶, "none" = 읽은 페이지에서만 찾기
WEB_SEARCH = "wiki"
# 인터넷을 사람처럼 화면으로 볼지(브라우저 창을 띄워 화면 글자를 읽고 마우스로 누름). True가 기본.
# 화면 장치(Pillow·pytesseract·pyautogui)가 없으면 그동안만 페이지 원본(HTML)을 읽는다.
WEB_BY_SCREEN = True
# 띄울 브라우저(윈도우 키 → 이 이름 → Enter, 앞에서부터 해 봄)
WEB_BROWSERS = ["chrome", "edge", "whale", "firefox"]
# 브라우저 검색 주소 틀({q} 자리에 찾을 말). 맨 앞의 것을 쓴다. 비워 두면 지금 페이지에서 찾기(Ctrl+F).
WEB_SEARCH_PAGES = [
    "https://search.naver.com/search.naver?query={q}",
    "https://www.bing.com/search?q={q}",
    "https://duckduckgo.com/?q={q}",
    "https://www.google.com/search?q={q}",
    "https://ko.wikipedia.org/w/index.php?search={q}",
]

# ── 사람이 하는 걸 보고 배우기(따라 하기) ──
# 프로그램이 켜져 있으면 사람이 PC로 하는 것(누른 곳의 글자, 휠, 단축키, 친 글자)을 보고 배운다.
# 사용자가 정한 것: 친 글자 전부, 모든 창. ※ 친 글자에는 비밀번호도 섞일 수 있고 기억 파일에 남는다.
# 끄려면 False. (pynput 필요)
WATCH_PERSON = True

# ── 로그인 계정 (회원가입한 사이트, 어려운 곳 들어가기용) ──
# 네가 만든 계정을 여기 넣으면 그 사이트에 로그인해서 들어간다.
#   예) ACCOUNTS = {"naver.com": {"id":"내아이디", "pw":"내비번"}}
ACCOUNTS = {
    # "사이트도메인": {"id": "...", "pw": "..."},
}

# ── 화면 보는 방식 / 행동 ──
SEE_LIKE_HUMAN = True   # True면 스크린샷+OCR로 사람처럼 화면 보기(OCR 설치 필요)
HUMAN_LIKE = False       # 사람처럼 마우스·스크롤·대기. 처음엔 꺼 둠(컴퓨터처럼). 켜고 끄는 건 사람이 정한다.
                         # ※ 봇 탐지를 피하려는 용도라 아기가 스스로 켜게 만들지는 않음.
SHOW_BROWSER = True      # 사람처럼 진짜 브라우저 창이 뜬다(네 컴퓨터). 창을 못 띄우면 자동으로 화면만.

# ── VirusTotal 검사 (안전 필터에 추가) ──
# 사이트를 열기 전에 VirusTotal(70여 개 백신)로도 검사한다.
# 쓰려면 무료 API 키가 필요하다:
#   1) https://www.virustotal.com 가입
#   2) 로그인 후 우측 상단 이름 > API key 복사
#   3) 아래에 붙여넣기 (또는 환경변수 VT_API_KEY 로 설정)
# 무료 제한: 하루 500회, 분당 4회. 그래서 정적 필터를 통과한 URL만 검사한다.
# 키가 비어 있으면 VirusTotal 검사는 꺼지고, 기존 정적 필터만 동작한다.
VIRUSTOTAL_API_KEY = ""
# 악성 판정 엔진이 몇 개 이상이면 위험으로 볼지(1이면 한 개만 걸려도 막음)
VIRUSTOTAL_MALICIOUS_THRESHOLD = 1
# VirusTotal을 사람처럼(브라우저로 사이트 방문) 검사할지. True=사람 방식 우선.
# 브라우저 검사가 실패하면 자동으로 API로 넘어간다(API 키가 있을 때).
VIRUSTOTAL_USE_BROWSER = True
# VirusTotal 검사 자체를 켤지/끌지. 너무 느리면 False로 끄면 된다
# (그래도 위험파일·유튜브·생IP·의심도메인·URLhaus 정적 필터는 계속 동작).
VIRUSTOTAL_ENABLE = True

# ── 자비스: 아기가 볼 수 있는 파일·실행할 수 있는 프로그램 (네가 직접 적는 곳) ──
# 적어 둔 폴더 안만 본다(읽기만 — 지우기·고치기 없음). 비워 두면 내 PC 파일은 안 본다.
#   예) 윈도우: ALLOWED_FOLDERS = [r"C:\Users\나\Documents\AGI에게_보여줄_것"]
ALLOWED_FOLDERS = []
# 적어 둔 프로그램만 실행한다(전체 경로). 아기는 '사람이 부탁한 것'일 때만 실행한다.
#   예) ALLOWED_PROGRAMS = [r"C:\Windows\System32\notepad.exe"]
ALLOWED_PROGRAMS = []

# ── 집의 부모 자리: 사용자, 사용자가 없을 땐 이 PC의 올라마(Ollama) (2026-12-09 사용자가 정함, parent.py) ──
# 사이트에서 말하기·👍👎·대답하기를 하면 그때부터 PARENT_USER_FRESH초 동안은 사용자가 부모다.
# 그 뒤엔 올라마가 켜져 있으면 올라마가 부모를 하고, 올라마도 없으면 부모 자리는 비어 있다(아기 물음은 사이트에서 기다림).
# 올라마: https://ollama.com 에서 받아 설치하고 대화 모델을 하나 받아 두면(예: ollama pull 모델이름) 저절로 찾아 쓴다.
OLLAMA_URL = "http://127.0.0.1:11434"   # 이 PC 안만 받는다(127.0.0.1·localhost) — 다른 컴퓨터 주소는 거절
OLLAMA_MODEL = None       # None이면 깔린 대화 모델 중 올라마가 알려 준 첫 번째. 고르려면 이름을 적는다.
OLLAMA_TIMEOUT = 60       # 한 번 물을 때 이만큼(초) 기다린다(처음 모델을 올릴 땐 오래 걸릴 수 있음)
PARENT_USER_FRESH = 600   # 사용자가 무언가 한 뒤 이만큼(초) 동안은 사용자가 부모(정해 둔 값 — 바꿔도 됨)
PARENT_TALK_GAP = 10      # 올라마 부모: 이만큼 걸음 동안 아무도 말이 없고 아기가 새것을 보면 먼저 말을 건넴(정해 둔 값)
