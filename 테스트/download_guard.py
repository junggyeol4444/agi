"""내려받은 파일 확인(VirusTotal) — 사용자가 정함(2026-11-30).

  - 내려받기 폴더에 새 파일이 생기면 다 받아질 때까지 기다린 뒤 지문(SHA-256)을 만들고,
    VirusTotal에 '이 지문의 검사 결과'만 물어본다. 파일 자체는 올리지 않는다
    (올린 파일은 VirusTotal의 유료 고객·보안 회사에 공유될 수 있어서).
  - 무료(공개) API 제한을 지킨다: 1분에 4번, 하루 500번. 무료 API는 상업용으로 쓰면 안 된다.
  - 판정: 위험(여러 백신이 악성) / 의심(일부만 악성·의심) / 깨끗(검사 기록이 있고 아무도 악성이라 안 함)
          / 모름(VirusTotal이 처음 보는 파일) / 확인 못 함(키 없음·연결 안 됨)
  - 진짜 화면에서 아기는 '깨끗'이 아닌 내려받은 파일을 누르거나 열지 않고 사람에게 알린다.
한계: 깨끗하다고 나와도 안전하다는 보장은 아니다(새 악성·특정인을 노린 공격, 백신 오진).
"""
import hashlib
import json
import os
import time

VT_URL = "https://www.virustotal.com/api/v3/files/"
MIN_INTERVAL = 15.0        # 1분에 4번
DAILY_LIMIT = 500
PARTIAL = (".crdownload", ".part", ".partial", ".download", ".tmp")
BAD_ENGINES = 3            # 이만큼 이상의 백신이 악성이라 하면 '위험'
OK = "깨끗"


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _urllib_fetch(url, headers, timeout=20):
    import urllib.error
    import urllib.request
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


class VirusTotal:
    """지문으로 검사 결과만 묻는다(GET /files/{sha256}). fetch(url, headers) -> (상태, 본문)."""

    def __init__(self, api_key, fetch=None, now=time.time):
        self.api_key = api_key
        self.fetch = fetch or _urllib_fetch
        self.now = now
        self.last = -1e9
        self.day, self.used = None, 0

    def wait_needed(self):
        day = time.strftime("%Y-%m-%d", time.gmtime(self.now()))
        if day != self.day:
            self.day, self.used = day, 0
        if self.used >= DAILY_LIMIT:
            return float("inf")
        return max(0.0, MIN_INTERVAL - (self.now() - self.last))

    def lookup(self, sha256):
        if not self.api_key:
            return {"error": "VirusTotal 키가 없음(config.VIRUSTOTAL_API_KEY 또는 환경변수 VT_API_KEY)"}
        w = self.wait_needed()
        if w:
            return {"wait": w}
        self.last = self.now()
        self.used += 1
        try:
            status, body = self.fetch(VT_URL + sha256, {"x-apikey": self.api_key, "accept": "application/json",
                                                         "user-agent": "AGI-baby (personal, non-commercial)"})
        except Exception as e:
            return {"error": f"연결 안 됨: {type(e).__name__}"}
        if status == 404:
            return {"found": False}
        if status == 429:
            self.last = self.now() + 60
            return {"wait": 60.0}
        if status != 200:
            return {"error": f"VirusTotal 응답 {status}"}
        try:
            attrs = json.loads(body.decode("utf-8"))["data"]["attributes"]
            stats = dict(attrs.get("last_analysis_stats") or {})
        except Exception:
            return {"error": "응답을 읽을 수 없음"}
        return {"found": True, "stats": stats}


def judge(result, bad_engines=BAD_ENGINES):
    if "error" in result:
        return "확인 못 함"
    if not result.get("found"):
        return "모름"
    st = result.get("stats") or {}
    bad, sus = int(st.get("malicious", 0)), int(st.get("suspicious", 0))
    if bad >= bad_engines:
        return "위험"
    if bad or sus:
        return "의심"
    return OK


class DownloadGuard:
    """내려받기 폴더를 지켜보며 새 파일을 하나씩 확인한다(맨 위 파일만)."""

    def __init__(self, folders, checker, bad_engines=BAD_ENGINES, now=time.time):
        self.folders = [f for f in folders if f]
        self.checker = checker
        self.bad_engines = bad_engines
        self.now = now
        self.seen = {}          # 경로 -> (크기, 바뀐 시각) 처음 볼 때
        self.files = {}         # 경로 -> {"name", "sha256", "verdict", "stats", "why", "at"}
        self.queue = []
        self._started = False

    def _scan(self):
        found = {}
        for d in self.folders:
            try:
                names = os.listdir(d)
            except OSError:
                continue
            for n in names:
                p = os.path.join(d, n)
                if n.lower().endswith(PARTIAL) or not os.path.isfile(p):
                    continue
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                found[p] = (st.st_size, st.st_mtime)
        return found

    def poll(self):
        """한 번 살핀다. 처음 켤 때 이미 있던 파일은 '전부터 있던 것'으로 둔다(아기가 받은 게 아님)."""
        cur = self._scan()
        if not self._started:
            self._started = True
            for p, sig in cur.items():
                self.files[p] = {"name": os.path.basename(p), "verdict": "전부터 있음", "sig": sig}
            self.seen = dict(cur)
            return []
        changed = []
        for p, sig in cur.items():
            old = self.files.get(p)
            if old is not None and old.get("sig") == sig:
                continue
            if self.seen.get(p) != sig:            # 아직 받는 중일 수 있음: 다음에 크기가 같으면 확인
                self.seen[p] = sig
                self.files[p] = {"name": os.path.basename(p), "verdict": "확인 중", "sig": None}
                continue
            if p not in self.queue:
                self.queue.append(p)
                self.files[p] = {"name": os.path.basename(p), "verdict": "확인 중", "sig": sig}
        if self.queue:
            p = self.queue[0]
            info = self.files[p]
            try:
                info["sha256"] = info.get("sha256") or sha256_of(p)
            except OSError as e:
                info.update(verdict="확인 못 함", why=f"못 읽음: {type(e).__name__}")
                self.queue.pop(0)
                return [info]
            r = self.checker.lookup(info["sha256"])
            if "wait" in r:
                return []
            self.queue.pop(0)
            info.update(verdict=judge(r, self.bad_engines), stats=r.get("stats"), why=r.get("error"), at=self.now())
            changed.append(info)
        return changed

    def blocked(self, word):
        """아기가 누르려는 글자가 '깨끗'이 아닌 내려받은 파일이면 그 정보."""
        if not word:
            return None
        w = str(word).strip()
        for info in self.files.values():
            if info.get("verdict") in (OK, "전부터 있음"):
                continue
            name = info["name"]
            if w == name or w == name.rsplit(".", 1)[0]:
                return info
        return None

    def summary(self, n=10):
        rows = [i for i in self.files.values() if i.get("verdict") != "전부터 있음"]
        rows.sort(key=lambda i: i.get("at") or 0, reverse=True)
        return [{"파일": i["name"], "판정": i["verdict"], "백신": i.get("stats"), "이유": i.get("why")} for i in rows[:n]]


def default_folders():
    try:
        import config
        f = list(getattr(config, "DOWNLOAD_FOLDERS", []) or [])
        if f:
            return f
    except Exception:
        pass
    return [os.path.join(os.path.expanduser("~"), "Downloads")]


def api_key():
    k = os.environ.get("VT_API_KEY")
    if k:
        return k
    try:
        import config
        return getattr(config, "VIRUSTOTAL_API_KEY", "") or ""
    except Exception:
        return ""
