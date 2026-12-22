"""사람이 하는 걸 보고 배우기(person_watch.py) — 가짜 입력·가짜 화면으로만 시험.

  1. 사람이 누른 곳: 누르는 순간의 둘레 화면에서 무슨 글자를 눌렀는지 읽는다(창·프로그램도).
  2. 두 번 누르기 = 열기, 휠 = 내려 읽기(모아서), Alt+← = 뒤로, 단축키, 친 글자(Enter까지 = 검색).
     한글은 키로는 영문으로 보여서 Enter 순간 입력칸 화면 글자로 읽는다.
  3. 아기 자신이 넣은 입력은 사람 것으로 치지 않는다(시각 거르개).
  4. 따라 하기: 같은 프로그램에서 그 글자가 보이면 사람이 했던 걸 고른다. 안 보이면 고르지 않는다.
     사람이 '그다음에' 한 것을 더 고른다.
  5. 엔진: 사람이 누른 말을 아기도 궁금해하고(같이 보기), 같은 화면에서 따라 해 보고, 저장 후에도 그대로.
"""
import pathlib
import random
import tempfile

import person_watch as pw


class Shot:
    def __init__(self, words):
        self.words = words


class FakeIO:
    """가짜 화면: 누른 곳 둘레 사진(Shot)에서 글자를 읽어 준다."""
    title = "고래 - 위키백과 - Chrome"

    def read_text(self, img):
        return img.words

    def active_title(self):
        return self.title

    def capture(self, bbox=None):
        return Shot([])


class FakeEvents:
    def __init__(self):
        self.q = []
        self.running = True

    def take(self):
        out, self.q = self.q, []
        return out

    def stop(self):
        self.running = False


def click(ev, t, x, y, words, title="고래 - 위키백과 - Chrome"):
    # 둘레 사진: box 왼쪽 위가 (x-160, y-40). 글자 위치는 사진 안 좌표.
    ev.q.append({"kind": "click", "t": t, "x": x, "y": y, "button": "left",
                 "shot": {"img": Shot(words), "box": (x - 160, y - 40, x + 160, y + 40), "title": title}})


def key(ev, t, k, ch=None, mods=()):
    ev.q.append({"kind": "key", "t": t, "key": k, "char": ch, "mods": list(mods)})


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return ok


def main():
    results = []
    io, ev = FakeIO(), FakeEvents()
    w = pw.PersonWatcher(io, ev)
    # 누른 곳 가운데(사진 안 160,40)에 '포유류', 옆에 '고래는'
    click(ev, 10.0, 500, 300, [("고래는", 60, 30, 50, 20), ("포유류", 140, 30, 40, 20)])
    steps = w.drain()
    s = steps[0] if steps else {}
    results.append(check("누른 글자를 읽음(창·프로그램도)", s.get("do") == "click" and s.get("word") == "포유류"
                         and s.get("app") == "Chrome" and "고래는" in s.get("near", []) and s.get("as") == "follow"))

    click(ev, 20.0, 300, 300, [("문서", 140, 30, 40, 20)], title="바탕화면")
    click(ev, 20.2, 301, 300, [("문서", 140, 30, 40, 20)], title="바탕화면")
    ev.q.append({"kind": "scroll", "t": 21.0, "x": 1, "y": 1, "dy": -2})
    ev.q.append({"kind": "scroll", "t": 21.1, "x": 1, "y": 1, "dy": -3})
    key(ev, 22.0, "left", mods=["alt"])
    key(ev, 23.0, "c", "c", mods=["ctrl"])
    for i, ch in enumerate("whale"):
        key(ev, 24.0 + i * 0.1, ch, ch)
    key(ev, 24.6, "backspace")
    key(ev, 24.7, "e", "e")
    key(ev, 25.0, "enter")
    steps = w.drain()
    kinds = [(x["do"], x.get("as")) for x in steps]
    results.append(check("두 번 누르기 = 열기", steps[0]["do"] == "double" and steps[0]["as"] == "run"
                         and steps[0]["word"] == "문서"))
    results.append(check("휠은 모아서 '내려 읽기'", ("scroll", "read") in kinds
                         and next(x for x in steps if x["do"] == "scroll")["amount"] == -5))
    results.append(check("Alt+← = 뒤로, 단축키", ("key", "back") in kinds
                         and any(x.get("keys") == "ctrl+c" for x in steps)))
    typed = next((x for x in steps if x["do"] == "type"), {})
    results.append(check("친 글자(지우기 반영) + Enter = 검색", typed.get("text") == "whale" and typed.get("as") == "search"))

    # 한글: 키로는 영문(dkssud)으로 보이지만 Enter 순간 입력칸 화면에 '안녕'이 보임(입력칸 이름표 '검색'은 빼고)
    click(ev, 25.5, 500, 300, [("검색", 20, 30, 40, 20)])
    for i, ch in enumerate("dkssud"):
        key(ev, 26.0 + i * 0.1, ch, ch)
    ev.q.append({"kind": "key", "t": 27.0, "key": "enter", "char": None, "mods": [],
                 "shot": {"img": Shot([("검색", 20, 30, 40, 20), ("안녕", 150, 32, 40, 20), ("도움말", 140, 70, 40, 10)]),
                          "box": (340, 260, 660, 340), "title": "고래 - 위키백과 - Chrome"}, "at": (500, 300)})
    typed = next((x for x in w.drain() if x["do"] == "type"), {})
    results.append(check("한글은 화면으로 읽음(키로는 dkssud)", typed.get("text") == "안녕"
                         and typed.get("keys_text") == "dkssud"))

    # 아기 자신의 입력은 빼기
    w.own_input(30.0)
    click(ev, 30.5, 500, 300, [("포유류", 140, 30, 40, 20)])
    results.append(check("아기 자신이 넣은 입력은 사람 것으로 안 침", w.drain() == []))

    # 따라 하기
    im = pw.Imitation()
    for x in [{"app": "Chrome", "as": "follow", "word": "포유류", "do": "click"},
              {"app": "Chrome", "as": "follow", "word": "고래", "do": "click"},
              {"app": "Chrome", "as": "follow", "word": "포유류", "do": "click"},
              {"app": "Chrome", "as": "follow", "word": "젖", "do": "click"},
              {"app": "메모장", "as": "follow", "word": "파일", "do": "click"}]:
        im.observe(x)
    results.append(check("같은 프로그램에서 보이는 것 중 사람이 자주 한 것", im.suggest("Chrome", ["포유류", "고래"]) [:2]
                         == ("follow", "포유류")))
    results.append(check("안 보이는 글자는 고르지 않음", im.suggest("Chrome", ["바다"]) is None
                         and im.suggest("메모장", ["포유류"]) is None))
    results.append(check("사람이 '그다음에' 한 것을 더 고름", im.suggest("Chrome", ["포유류", "고래", "젖"],
                                                                 last="follow|포유류")[:2] == ("follow", "고래")))
    im2 = pw.Imitation()
    im2.restore(im.snapshot())
    results.append(check("저장·되살리기", im2.snapshot() == im.snapshot()))

    # 엔진: 바탕화면에서 사람이 '메모장'을 누르는 걸 보고 → 궁금해하고, 같은 화면에서 따라 함
    import baby
    import screen_world as sw
    import computer_world as cw

    class DeskPC:
        SCREENS = {"desktop": ("바탕화면", ["휴지통", "문서", "메모장", "사진"]), "notepad": ("제목 없음 - 메모장", ["파일", "편집"])}

        def __init__(self):
            self.state, self.prev, self.t, self.idle, self.did, self.missing = "desktop", [], 1000.0, 10_000.0, [], []

        def now(self): return self.t
        def sleep(self, s): self.t += s
        def idle_seconds(self): return self.idle
        def capture(self, bbox=None): return "image"
        def active_title(self): return self.SCREENS[self.state][0]

        def read_text(self, img):
            if isinstance(img, Shot):          # 누른 곳 둘레 사진
                return img.words
            return [(x, 100 * i, 50, 40, 20) for i, x in enumerate(self.SCREENS[self.state][1])]

        def click(self, x, y, double=False):
            self.did.append(("click", x, y))
            if (x, y) == (220, 60):
                self.prev.append(self.state)
                self.state = "notepad"

        def scroll(self, n): self.did.append(("scroll", n))

        def hotkey(self, *k):
            self.did.append(("hotkey",) + k)
            if k == ("alt", "left") and self.prev:
                self.state = self.prev.pop()
            if k == ("win", "d"):
                self.state = "desktop"

        def press(self, k): self.did.append(("press", k))
        def type_text(self, t): self.did.append(("type", t))

    events = FakeEvents()
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("screen", True)
        sw.make_io = DeskPC
        pw.make_events = lambda io=None: events
        random.seed(7)
        b = baby.Baby()
        env = b._active_world()
        results.append(check("엔진: 화면 세상에 '사람 보기'가 붙음", isinstance(env.watcher, pw.PersonWatcher)))
        for i in range(3):     # 사람이 바탕화면에서 '메모장'을 누름(세 번)
            events.q.append({"kind": "click", "t": 2000.0 + i, "x": 220, "y": 60, "button": "left",
                             "shot": {"img": Shot([("메모장", 140, 30, 40, 20)]), "box": (60, 20, 380, 100),
                                      "title": "바탕화면"}})
        b.live(1)
        results.append(check("엔진: 사람이 누른 말을 아기도 궁금해함(같이 보기)", b.curiosity.get("메모장", 0) >= 3
                             and any("사람이 함" in line for line in b.computer_log)))
        env.io.state = "desktop"
        env.screen = env._look()
        # (전엔 따라 하기 확률을 1로 했다. 이제는 사람이 한 것 중 아직 따라 해 본 적 없는 것이면 따라 함 — 진행기록 138)
        n = len(env.io.did)
        for _ in range(3):
            b.current_goal = {}
            env.io.state = "desktop"
            env.screen = env._look()
            b.live(1)
            if ("click", 220, 60) in env.io.did[n:]:
                break
        results.append(check("엔진: 같은 화면에서 사람이 한 걸 따라 함", ("click", 220, 60) in env.io.did[n:]
                             and any("따라 해 봄" in line for line in b.computer_log)))
        b.save()
        c = baby.Baby()
        c.load_recovering()
        results.append(check("엔진: 저장 후에도 사람을 보고 배운 것 그대로",
                             c._imitation().acts == b._imitation().acts and "사람을 보고 배운 것" in c.growth_view()))
        baby.set_setting("screen", False)

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
