"""인터넷을 사람처럼(화면으로) 보기 — 가짜 PC·가짜 브라우저로만 시험(진짜 화면·인터넷 안 씀).

  1. 브라우저 창을 사람처럼 띄운다(윈도우 키 → 이름 → Enter), 주소창에 시작 주소를 쳐서 간다.
  2. 페이지는 화면 글자(OCR)로 읽는다. 주소창 글자는 읽을 글에서 빼고, 지금 주소로 쓴다.
  3. 링크인지는 마우스를 올려 손가락 모양이 되는지로 안다. 링크를 누르면 간다.
  4. robots.txt는 보지 않는다(사용자가 빼라고 함) — 어느 링크든 누르면 간다.
  5. 검색: 검색 주소를 주소창에 쳐서. 검색 주소가 없으면 이 페이지에서 찾기(Ctrl+F).
  6. 페이지 원본(HTML)은 안 가져온다 — 페이지는 화면으로만 읽는다.
  7. 엔진: 인터넷 모드면 브라우저 화면 세상으로 산다(장치가 있을 때), 없으면 예전 방식.
"""
import pathlib
import random
import tempfile

import computer_world as cw
import screen_world as sw
import web_source as ws

PAGES = {
    "https://wiki.example/start": ("시작", [("고래는", None), ("바다에", None), ("산다", None), ("포유류", "https://wiki.example/mammal"),
                                         ("비밀", "https://wiki.example/private/x"), ("상어", "https://fish.example/shark")]),
    "https://wiki.example/mammal": ("포유류", [("포유류는", None), ("젖을", None), ("먹인다", None), ("고래", "https://wiki.example/start")]),
    "https://wiki.example/private/x": ("비밀", [("숨긴", None), ("글", None)]),
    "https://fish.example/shark": ("상어", [("상어는", None), ("물고기", None)]),
    "https://search.example/find?q=%EA%B3%A0%EB%9E%98": ("찾기", [("고래", "https://wiki.example/start"), ("결과", None)]),
}
import urllib.request

fetched = []


def _no_net(*a, **k):
    """시험 중에는 인터넷을 쓰지 않는다: 누가 열려고 하면 기록만 하고 막는다."""
    fetched.append(a[0] if a else k)
    raise RuntimeError("시험 중 인터넷 안 씀")


urllib.request.urlopen = _no_net


class Img:
    size = (1000, 800)


class FakeBrowserPC:
    """가짜 PC: 바탕화면, 시작 메뉴, 브라우저(주소창·링크·손가락 커서)."""

    def __init__(self):
        self.mode, self.url, self.back = "desktop", None, []
        self.typed, self.cursor = "", None
        self.t, self.idle = 1000.0, 10_000.0
        self.did, self.missing = [], []
        self.find = None

    def now(self): return self.t
    def sleep(self, s): self.t += s
    def idle_seconds(self): return self.idle
    def capture(self, bbox=None): return Img()

    def active_title(self):
        if self.mode == "browser":
            return (PAGES.get(self.url, ("빈 페이지", []))[0]) + " - Chrome"
        return "시작" if self.mode == "start" else "바탕화면"

    def _words(self):
        if self.mode != "browser":
            return [("휴지통", None), ("문서", None)]
        return [(self.url.split("://", 1)[1], None)] + list(PAGES.get(self.url, ("", []))[1])

    def read_text(self, img):
        out = []
        for i, (w, _) in enumerate(self._words()):
            y = 10 if (self.mode == "browser" and i == 0) else 200 + 40 * i
            out.append((w, 100 + 10 * i, y, 60, 20))
        return out

    def _at(self, x, y):
        for (w, link), (t, wx, wy, ww, wh) in zip(self._words(), self.read_text(None)):
            if wx <= x <= wx + ww and wy <= y <= wy + wh:
                return w, link
        return None, None

    def _go(self, url):
        if self.url:
            self.back.append(self.url)
        self.url = url

    def move(self, x, y):
        self.cursor = (x, y)

    def cursor_is_hand(self):
        w, link = self._at(*self.cursor)
        return link is not None

    def click(self, x, y, double=False):
        self.did.append(("click", x, y))
        w, link = self._at(x, y)
        if link:
            self._go(link)

    def scroll(self, n): self.did.append(("scroll", n))

    def hotkey(self, *k):
        self.did.append(("hotkey",) + k)
        if k == ("ctrl", "l"):
            self.mode_input = "address"
        elif k == ("ctrl", "f"):
            self.mode_input = "find"
        elif k == ("alt", "left") and self.back:
            self.url = self.back.pop()

    def press(self, k):
        self.did.append(("press", k))
        if k == "win":
            self.mode, self.mode_input = "start", "start"
        elif k == "enter":
            mi = getattr(self, "mode_input", None)
            if mi == "start" and self.typed == "chrome":
                self.mode, self.url = "browser", "about:blank"
            elif mi == "address":
                self._go(self.typed)
            elif mi == "find":
                self.find = self.typed
            self.mode_input = None
        elif k == "esc" and self.mode == "start":
            self.mode = "desktop"

    def type_text(self, t):
        self.did.append(("type", t))
        self.typed = t


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return ok


def main():
    results = []
    pc = FakeBrowserPC()
    w = sw.BrowserWorld(pc, person=cw.RealPerson(), seed=1, start_urls=["https://wiki.example/start"],
                        browsers=["edge-없음", "chrome"], search_pages=["https://search.example/find?q={q}"])
    obs, *_ = w.step("read")
    results.append(check("브라우저를 사람처럼 띄우고 시작 주소로 감",
                         ("type", "chrome") in pc.did and ("hotkey", "ctrl", "l") in pc.did
                         and ("type", "https://wiki.example/start") in pc.did and w.opened
                         and w.screen.title == "시작 - Chrome"))
    results.append(check("화면 글자로 읽고, 주소창 글자는 지금 주소로", w.screen.source == "https://wiki.example/start"
                         and "wiki.example/start" not in w.screen.words and w.screen.words[:3] == ["고래는", "바다에", "산다"]))
    results.append(check("마우스를 올려 손가락 모양으로 링크를 앎(아직 안 본 글자는 모름)",
                         w.link_seen["https://wiki.example/start"] == {"고래는": False, "바다에": False, "산다": False,
                                                                       "포유류": True}
                         and w.screen.links == {"포유류"} and "link:yes" in w.observation()))
    w.step("read")
    results.append(check("더 읽으면 그 글자들도 올려 봄", w.screen.links == {"포유류", "비밀", "상어"}))

    # robots.txt는 보지 않음: 막아 둔 곳(/private)도 누르면 간다
    w.focus = "비밀"
    w.step("follow")
    results.append(check("robots.txt를 보지 않음(막아 둔 곳도 감)", pc.url == "https://wiki.example/private/x"
                         and w.screen.title == "비밀 - Chrome"))
    w.step("back")

    # 다른 사이트로 링크 따라가기
    w.step("read")
    w.focus = "상어"
    w.step("follow")
    results.append(check("링크를 눌러 다른 사이트로", pc.url == "https://fish.example/shark" and w.screen.title == "상어 - Chrome"
                         and w.screen.source == "https://fish.example/shark"))
    w.step("back")
    results.append(check("뒤로(Alt+←)", pc.url == "https://wiki.example/start"))

    # 링크 아닌 글자를 눌러도 안 바뀜
    w.focus = "산다"
    w.step("follow")
    results.append(check("링크 아닌 글자는 눌러도 그대로", pc.url == "https://wiki.example/start" and w.last_effect == "same"))

    # 검색: 막힌 검색 주소는 건너뛰고 허락된 것
    w.focus = "고래"
    w.step("search")
    results.append(check("검색은 검색 주소를 주소창에 쳐서", pc.url == "https://search.example/find?q=%EA%B3%A0%EB%9E%98"))
    w.search_pages = []
    w.step("search")
    results.append(check("검색 주소가 없으면 이 페이지에서 찾기(Ctrl+F)", ("hotkey", "ctrl", "f") in pc.did and pc.find == "고래"))

    results.append(check("인터넷에서 아무것도 직접 안 가져옴(페이지는 화면으로만)", fetched == []))

    # 엔진: 인터넷 모드 → 브라우저 화면 세상
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("world", "computer")
        baby.set_setting("internet", True)
        sw.make_io = FakeBrowserPC
        # 시작 주소는 가짜 사이트
        orig_start = ws.default_start_urls
        ws.default_start_urls = lambda: ["https://wiki.example/start"]
        random.seed(2)
        b = baby.Baby()
        env = b._active_world()
        ok_kind = isinstance(env, sw.BrowserWorld) and env.source.kind == "internet"
        b.live(12)
        results.append(check("엔진: 인터넷 모드면 브라우저 화면 세상에서 삶", ok_kind and env.opened
                             and any(p["source"] == "https://wiki.example/start" for p in b.read_pages.values())))
        ws.default_start_urls = orig_start
        sw.make_io = lambda: type("NoDevices", (), {"missing": ["pyautogui"]})()
        b._env = None
        env2 = b._active_world()
        results.append(check("엔진: 화면 장치가 없으면 예전 방식", not isinstance(env2, sw.ScreenWorld)
                             and env2.source.kind == "internet"))
        baby.set_setting("internet", False)

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
