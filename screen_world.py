"""진짜 화면 세상: 아기가 사용자 PC의 실제 화면을 보고(글자 읽기 OCR) 마우스·키보드로 쓴다.

사용자가 정한 것(2026-11-30):
  - 컴퓨터 전체를 쓴다(허락한 창만이 아니라). 키보드도 전부. 막는 것 없음.
  - 필요할 때마다 알아서 쓴다. 사람이 쓰고 있는 것 같으면 "컴퓨터 써도 돼?" 하고 묻고,
    10분 동안 대답이 없으면 그냥 쓴다.
  - 캡차(로봇 확인)는 우회하지 않는다: 만나면 그 화면에서는 멈추고 사람에게 부탁한다.
그 밖에 지키는 것:
  - 기본은 꺼짐(설정 'screen'). 마우스를 화면 왼쪽 위 구석으로 밀면 바로 멈춘다(pyautogui FAILSAFE).
  - 화면 사진은 저장하지 않는다(글자와 특징만 본다). 한 모든 조작은 action_log에 남는다.

화면 행동(컴퓨터 세상과 같은 8개):
  read   더 읽기(화면 속 다음 글자들, 끝이면 아래로 스크롤)
  follow 마음에 둔 글자를 누른다(그 글자 가운데를 클릭)
  back   뒤로(Alt+←)
  search 검색(윈도우 키 → 글자 치기 → Enter)
  ask    사람에게 묻는다(화면의 '아기가 물어본 것')
  wait   기다린다(다시 보기만)
  run    마음에 둔 글자를 더블클릭(열기·실행)
  home   바탕화면(Win+D)

실제 PC에 필요한 것: Pillow(화면 찍기), pytesseract + Tesseract-OCR(한국어 kor 데이터),
pyautogui(마우스·키보드), pyperclip(한글 입력). 윈도우 기준. 여기(개발 환경)에서는 가짜 장치로만 시험한다.
"""
import time

from computer_world import ComputerWorld, Screen, CHUNK

HUMAN_ACTIVE_SECONDS = 30      # 이 안에 사람 입력이 있었으면 '사람이 쓰는 중'
PERMISSION_WAIT_SECONDS = 600  # 물어보고 이만큼(10분) 대답이 없으면 그냥 쓴다
CAPTCHA_MARKS = ("captcha", "recaptcha", "로봇이 아닙니다", "i'm not a robot", "자동입력 방지", "보안문자", "자동 입력 방지")
CONTROL_ACTIONS = ("read", "follow", "back", "search", "run", "home")


class ScreenIO:
    """실제 PC 장치(윈도우). 없는 게 있으면 무엇을 깔아야 하는지 알려 준다."""

    def __init__(self, lang="kor+eng"):
        self.lang = lang
        self.missing = []
        try:
            from PIL import ImageGrab  # noqa: F401
        except Exception:
            self.missing.append("Pillow(pip install pillow)")
        try:
            import pytesseract  # noqa: F401
        except Exception:
            self.missing.append("pytesseract(pip install pytesseract) + Tesseract-OCR 프로그램(한국어 kor 데이터 포함)")
        try:
            import pyautogui
            pyautogui.FAILSAFE = True        # 마우스를 왼쪽 위 구석으로 → 멈춤
            pyautogui.PAUSE = 0.1
        except Exception:
            self.missing.append("pyautogui(pip install pyautogui)")

    # 보기
    def now(self):
        return time.time()

    def capture(self):
        from PIL import ImageGrab
        return ImageGrab.grab()

    def read_text(self, image):
        """화면 글자: [(글자, x, y, w, h)] 읽는 순서대로."""
        import pytesseract
        d = pytesseract.image_to_data(image, lang=self.lang, output_type=pytesseract.Output.DICT)
        out = []
        for i, t in enumerate(d.get("text", [])):
            t = (t or "").strip()
            try:
                conf = float(d["conf"][i])
            except Exception:
                conf = -1
            if t and conf >= 50:
                out.append((t, int(d["left"][i]), int(d["top"][i]), int(d["width"][i]), int(d["height"][i])))
        return out

    def active_title(self):
        try:
            import ctypes
            user32 = ctypes.windll.user32
            h = user32.GetForegroundWindow()
            n = user32.GetWindowTextLengthW(h)
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(h, buf, n + 1)
            return buf.value or "바탕화면"
        except Exception:
            return "화면"

    def idle_seconds(self):
        """마지막 키보드·마우스 입력 뒤 지난 초(윈도우). 모르면 None."""
        try:
            import ctypes

            class LASTINPUTINFO(ctypes.Structure):
                _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
            info = LASTINPUTINFO()
            info.cbSize = ctypes.sizeof(info)
            if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(info)):
                return None
            return (ctypes.windll.kernel32.GetTickCount() - info.dwTime) / 1000.0
        except Exception:
            return None

    # 손
    def click(self, x, y, double=False):
        import pyautogui
        (pyautogui.doubleClick if double else pyautogui.click)(x, y)

    def scroll(self, amount):
        import pyautogui
        pyautogui.scroll(amount)

    def hotkey(self, *keys):
        import pyautogui
        pyautogui.hotkey(*keys)

    def press(self, key):
        import pyautogui
        pyautogui.press(key)

    def type_text(self, text):
        import pyautogui
        if text.isascii():
            pyautogui.write(text, interval=0.03)
        else:
            # 한글은 붙여 넣기로 친다(사용자 클립보드가 이 글자로 바뀐다)
            import pyperclip
            pyperclip.copy(text)
            pyautogui.hotkey("ctrl", "v")

    def sleep(self, s):
        time.sleep(s)


def make_io():
    """엔진이 부르는 장치 만들기(시험에서는 가짜로 바꿔 낀다)."""
    return ScreenIO()


class ScreenSource:
    kind = "screen"

    def __init__(self):
        self.vocab = set()

    def titles(self):
        return []

    def search(self, query):
        return []

    def page(self, title):
        return None


class ScreenWorld(ComputerWorld):
    """실제 화면. 관측은 컴퓨터 세상과 같은 꼴(scr:screen, chg, link, who, match)."""

    def __init__(self, io, person=None, seed=None):
        self.io = io
        self.permission = "none"       # none(물은 적 없음) | asked | yes | no | timeout
        self.asked_at = None
        self.blocked = None            # "captcha" 등: 이 화면에선 조작하지 않음
        self.stopped = None            # 비상 멈춤(마우스 구석) 이유
        self.action_log = []           # 한 모든 조작(시각, 행동, 내용)
        self._own_input_at = 0.0       # 아기가 마지막으로 입력한 시각(사람 입력과 구별)
        self._boxes = {}
        self.guard = None              # 내려받은 파일 확인(download_guard.DownloadGuard), 엔진이 붙인다
        self.guard_events = []
        super().__init__(ScreenSource(), person=person, seed=seed, files=None)

    # 보기
    def _look(self):
        try:
            img = self.io.capture()
            words = self.io.read_text(img)
            title = self.io.active_title()
        except Exception as e:
            return Screen("error", "화면", ["화면"], (), source=f"screen-error:{type(e).__name__}")
        names, boxes = [], {}
        for t, x, y, w, h in words:
            names.append(t)
            boxes.setdefault(t, (x + w // 2, y + h // 2))
        self._boxes = boxes
        low = " ".join(names).lower()
        self.blocked = "captcha" if any(m in low for m in CAPTCHA_MARKS) else None
        return Screen("screen", title, names, set(names), source=f"screen:{title}",
                      text=" ".join(names))

    def _home(self):
        return self._look()

    # 사람이 쓰는 중인가(아기 자신의 입력은 빼고)
    def _human_active(self):
        idle = self.io.idle_seconds()
        if idle is None:
            return False
        last_input = self.io.now() - idle
        return idle < HUMAN_ACTIVE_SECONDS and last_input > self._own_input_at + 1.0

    def may_control(self):
        """지금 마우스·키보드를 써도 되나. (되는지, 이유)"""
        if self.stopped:
            return False, "멈춤: " + self.stopped
        if self.blocked == "captcha":
            return False, "로봇 확인(캡차) 화면 — 사람이 해 줘야 함"
        if not self._human_active() or self.permission in ("yes", "timeout"):
            return True, "사람이 안 쓰는 중" if not self._human_active() else "허락(" + self.permission + ")"
        if self.permission == "no":
            return False, "사람이 쓰지 말라고 함"
        if self.permission != "asked":
            self.permission, self.asked_at = "asked", self.io.now()
            return False, "사람이 쓰는 중 — 써도 되는지 물어봄"
        if self.io.now() - self.asked_at >= PERMISSION_WAIT_SECONDS:
            self.permission = "timeout"
            return True, "10분 동안 대답이 없어서 씀"
        return False, "대답 기다리는 중"

    def answer_permission(self, yes):
        self.permission = "yes" if yes else "no"
        self.asked_at = None

    def _do(self, what, fn, *args):
        self.action_log.append({"t": self.io.now(), "what": what, "args": list(args)})
        if len(self.action_log) > 1000:
            self.action_log = self.action_log[-1000:]
        try:
            fn(*args)
        except Exception as e:
            if type(e).__name__ == "FailSafeException":
                self.stopped = "마우스를 화면 구석으로 밀어서 멈춤(다시 켜려면 화면 설정에서)"
            else:
                self.action_log[-1]["error"] = f"{type(e).__name__}: {e}"
            return False
        self._own_input_at = self.io.now()
        return True

    def step(self, action, prev_sit=None, years=None, query=None):
        s = self.screen
        target = query or self.focus
        effect = "same"
        before = list(s.words)
        self.guard_events = []
        if self.guard is not None:
            try:
                self.guard_events = self.guard.poll()
            except Exception as e:
                self.guard_events = [{"name": "?", "verdict": "확인 못 함", "why": f"{type(e).__name__}: {e}"}]
        if action in CONTROL_ACTIONS:
            ok, why = self.may_control()
            self.last_control = why
            if not ok:
                action = "wait"        # 못 쓰면 보기만 한다
        if action in ("follow", "run") and self.guard is not None and target:
            hit = self.guard.blocked(target) or self.guard.blocked(s.resolve(target))
            if hit:
                # 내려받은 파일이 '깨끗'으로 확인되지 않았으면 누르거나 열지 않는다
                self.last_control = f"내려받은 파일 '{hit['name']}' — {hit['verdict']}: 사람이 확인해 줘야 열어요"
                action = "wait"
        if action == "read":
            if s.cursor + CHUNK < len(s.words):
                s.cursor += CHUNK
                effect = "more"
            elif self._do("scroll", self.io.scroll, -5):
                self.io.sleep(0.4)
                self.screen = self._look()
                effect = "new" if self.screen.words != before else "end"
        elif action in ("follow", "run"):
            pos = self._boxes.get(target) if target else None
            if pos is None and target:
                name = s.resolve(target)
                pos = self._boxes.get(name) if name else None
            if pos is not None and self._do("double-click" if action == "run" else "click",
                                            lambda x, y: self.io.click(x, y, double=(action == "run")), *pos):
                self.history.append(s)
                self.io.sleep(0.8)
                self.screen = self._look()
                effect = "new" if self.screen.words != before else "same"
        elif action == "back":
            if self._do("alt+left", self.io.hotkey, "alt", "left"):
                self.io.sleep(0.8)
                self.screen = self._look()
                effect = "new" if self.screen.words != before else "same"
        elif action == "search":
            if target and self._do("win", self.io.press, "win"):
                self.io.sleep(0.6)
                self._do("type", self.io.type_text, str(target))
                self.io.sleep(0.6)
                self._do("enter", self.io.press, "enter")
                self.io.sleep(1.2)
                self.history.append(s)
                self.screen = self._look()
                effect = "new" if self.screen.words != before else "same"
        elif action == "home":
            if self._do("win+d", self.io.hotkey, "win", "d"):
                self.io.sleep(0.6)
                self.screen = self._look()
                effect = "new" if self.screen.words != before else "same"
        elif action == "ask":
            if target:
                said_q = self.ask_text or target
                self.ask_text = None
                ans = dict(self.person.answer(target))
                ans.setdefault("understood", None if ans.get("waiting") else True)
                ans["asked"] = said_q
                self.history.append(s)
                self.screen = Screen("answer", target, [target] + str(ans.get("text") or "").split(), (),
                                     source="person", text=ans.get("text"))
                self.last_answer = ans
                effect = "new"
        else:  # wait: 다시 보기만
            look = self._look()
            if look.words != before or look.title != s.title:
                self.screen, effect = look, "new"
        if len(self.history) > 50:
            self.history = self.history[-50:]
        self.last_effect = effect
        self.tick += 1
        if self.screen.kind in ("screen", "answer") and effect in ("new", "more"):
            self.last_read = {"title": self.screen.title, "kind": self.screen.kind,
                              "words": self.screen.visible(), "text": self.screen.text,
                              "source": self.screen.source, "first_chunk": self.screen.cursor == 0}
        else:
            self.last_read = None
        self.last_event = self.person.maybe_talk(self.screen)
        heard = self.last_event.get("word") if self.last_event else None
        return self.observation(), 0.0, heard, ("ko" if heard else None)

    def observation(self):
        tokens = [f"scr:{self.screen.kind}", f"chg:{self.last_effect}",
                  "link:yes" if self._has_link() else "link:no",
                  "who:spoke" if self.last_event else "who:quiet"]
        if self.focus:
            # 실제 화면: 마음에 둔 말이 지금 창 제목에 들어 있나(찾던 걸 열었나)
            tokens.append("match:yes" if str(self.focus) in (self.screen.title or "") else "match:no")
        return tuple(tokens)

    def status(self):
        return {"permission": self.permission, "asked_at": self.asked_at, "blocked": self.blocked,
                "stopped": self.stopped, "last_control": getattr(self, "last_control", None),
                "missing": list(getattr(self.io, "missing", [])),
                "downloads": self.guard.summary() if self.guard is not None else None,
                "recent_actions": self.action_log[-10:]}

    def snapshot(self):
        d = super().snapshot()
        d["permission"] = self.permission
        return d

    def restore(self, d):
        # 화면은 다시 보면 된다(옛 화면을 믿지 않는다). 허락 '아니'만 이어 간다.
        if isinstance(d, dict) and d.get("permission") == "no":
            self.permission = "no"
