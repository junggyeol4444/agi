"""Round 127: the baby sees the real screen (text) and uses mouse and keyboard — with a fake PC.

  1. it sees the screen as words (OCR) with the window title; clicking a word clicks its centre
  2. read shows more words, then scrolls; search = Win, type, Enter; home = Win+D; back = Alt+Left
  3. while a person is using the PC it asks first; no answer for 10 minutes -> it uses the PC
  4. '응' lets it, '안 돼' stops it
  5. a robot check (captcha) stops control on that screen (no bypass)
  6. pushing the mouse to the corner (fail-safe) stops it
  7. the baby lives in this world: reads the screen, answers the permission question, saves
  8. downloaded files: VirusTotal by fingerprint only (no upload), 4 a minute; not-clean files are not opened
No real screen, mouse or keyboard is touched (fake device).
"""
import pathlib
import random
import tempfile

import computer_world as cw
import screen_world as sw


class FailSafeException(Exception):
    pass


class FakePC:
    SCREENS = {
        "desktop": ("바탕화면", ["메모장", "휴지통", "인터넷", "사진", "음악", "문서"]),
        "notepad": ("제목 없음 - 메모장", ["파일", "편집", "서식", "보기"]),
        "captcha": ("로그인", ["로봇이", "아닙니다", "확인"]),
    }

    def __init__(self):
        self.state, self.prev = "desktop", []
        self.t, self.idle = 1000.0, 10_000.0
        self.did = []
        self.missing = []
        self.typed = ""
        self.fail = False

    def now(self): return self.t
    def sleep(self, s): self.t += s
    def idle_seconds(self): return self.idle
    def capture(self): return "image"
    def active_title(self):
        if self.state.startswith("search:"):
            return "검색"
        return self.SCREENS[self.state][0]
    def read_text(self, img):
        words = [self.state[7:], "검색", "결과"] if self.state.startswith("search:") else self.SCREENS[self.state][1]
        return [(w, 100 * i, 50, 40, 20) for i, w in enumerate(words)]
    def _goto(self, st): self.prev.append(self.state); self.state = st
    def click(self, x, y, double=False):
        if self.fail:
            raise FailSafeException("corner")
        self.did.append(("dclick" if double else "click", x, y))
        words = self.read_text(None)
        hit = [w for w, wx, wy, ww, wh in words if wx + ww // 2 == x and wy + wh // 2 == y]
        if hit == ["메모장"]:
            self._goto("notepad")
    def scroll(self, n): self.did.append(("scroll", n))
    def hotkey(self, *k):
        self.did.append(("hotkey",) + k)
        if k == ("win", "d"):
            self._goto("desktop")
        elif k == ("alt", "left") and self.prev:
            self.state = self.prev.pop()
    def press(self, k):
        self.did.append(("press", k))
        if k == "enter":
            self._goto("search:" + self.typed)
    def type_text(self, t):
        self.did.append(("type", t)); self.typed = t


pc = FakePC()
w = sw.ScreenWorld(pc, person=cw.RealPerson(), seed=1)
assert w.screen.kind == "screen" and w.screen.title == "바탕화면" and w.screen.visible() == ["메모장", "휴지통", "인터넷", "사진"]
w.focus = "메모장"
obs, *_ = w.step("follow")
assert pc.did[-1] == ("click", 20, 60) and w.screen.title == "제목 없음 - 메모장" and "match:yes" in obs, (pc.did, obs)
w.step("home"); assert pc.state == "desktop"
w.step("read"); assert w.screen.visible() == ["음악", "문서"] and w.last_effect == "more"
w.step("read"); assert pc.did[-1] == ("scroll", -5)
w.focus = "음악"; w.step("search")
assert pc.did[-3:] == [("press", "win"), ("type", "음악"), ("press", "enter")] and w.screen.title == "검색"
w.step("back"); assert pc.did[-1] == ("hotkey", "alt", "left")
print("see and use ok", flush=True)

# 3) a person is using the PC: ask first, wait up to 10 minutes
pc.state = "desktop"; w.step("wait")
pc.t += 5; pc.idle = 2.0                      # someone touched the mouse after the baby
n = len(pc.did)
w.focus = "메모장"; w.step("follow")
assert len(pc.did) == n and w.permission == "asked", (w.permission, pc.did[n:])
pc.t += 9 * 60; pc.idle = 2.0; w.step("follow")
assert len(pc.did) == n, "used the PC before 10 minutes"
pc.t += 61; pc.idle = 2.0; w.step("follow")
assert len(pc.did) == n + 1 and w.permission == "timeout"
print("asks first, uses after 10 minutes ok", flush=True)

# 4) answers
w.answer_permission(False); pc.state = "desktop"; w.step("wait")
pc.t += 5; pc.idle = 1.0; n = len(pc.did)
w.focus = "메모장"; w.step("follow"); assert len(pc.did) == n
w.answer_permission(True); w.step("follow"); assert len(pc.did) == n + 1
pc.idle = 10_000.0
print("yes / no ok", flush=True)

# 5) captcha: no bypass, stop and ask a person
pc.state = "captcha"; w.step("wait")
assert w.blocked == "captcha"
n = len(pc.did); w.focus = "확인"; w.step("follow")
assert len(pc.did) == n and "캡차" in w.last_control
print("captcha stops control ok", flush=True)

# 6) fail-safe
pc.state = "desktop"; w.step("wait"); pc.fail = True
w.focus = "메모장"; w.step("follow")
assert w.stopped and "구석" in w.stopped
pc.fail = False; n = len(pc.did); w.step("follow"); assert len(pc.did) == n
print("fail-safe stops ok", flush=True)

# 8) downloaded files are checked with VirusTotal by fingerprint only; not-clean files are not opened
import json, os, tempfile as _tf
import download_guard as dg
with _tf.TemporaryDirectory() as dl:
    clock = [5000.0]
    calls = []
    (pathlib.Path(dl) / "before.exe").write_bytes(b"old")
    bodies = {b"evil": 12, b"odd": 1, b"fine": 0}
    shas = {dg.hashlib.sha256(k).hexdigest(): v for k, v in bodies.items()}
    def fetch(url, headers):
        calls.append((url, dict(headers)))
        n = shas.get(url.rsplit("/", 1)[1])
        if n is None:
            return 404, b"{}"
        return 200, json.dumps({"data": {"attributes": {"last_analysis_stats": {"malicious": n, "suspicious": 0, "undetected": 60}}}}).encode()
    vt = dg.VirusTotal("KEY", fetch=fetch, now=lambda: clock[0])
    g = dg.DownloadGuard([dl], vt, now=lambda: clock[0])
    g.poll()                                            # files already there are not the baby's downloads
    for name, data in (("nasty.exe", b"evil"), ("odd.exe", b"odd"), ("good.exe", b"fine"), ("new.exe", b"never seen"),
                       ("half.exe.crdownload", b"partial")):
        (pathlib.Path(dl) / name).write_bytes(data)
    g.poll()                                            # first sighting: maybe still downloading
    assert all(i["verdict"] == "확인 중" for n, i in g.files.items() if not n.endswith("before.exe"))
    for _ in range(8):
        g.poll(); clock[0] += 16                         # at most 1 lookup per 15 s (4 a minute)
    v = {i["name"]: i["verdict"] for i in g.files.values()}
    assert v == {"before.exe": "전부터 있음", "nasty.exe": "위험", "odd.exe": "의심", "good.exe": "깨끗", "new.exe": "모름"}, v
    assert all(u.startswith(dg.VT_URL) and h["x-apikey"] == "KEY" for u, h in calls) and len(calls) == 4, calls
    n = len(calls); (pathlib.Path(dl) / "x.exe").write_bytes(b"x"); g.poll(); g.poll(); g.poll()
    assert len(calls) <= n + 1, "rate limit"
    nokey = dg.VirusTotal("", fetch=fetch)
    assert dg.judge(nokey.lookup("0" * 64)) == "확인 못 함"
    # the baby does not open what is not clean
    FakePC.SCREENS["downloads"] = ("다운로드", ["nasty.exe", "good.exe", "new.exe"])
    pc2 = FakePC(); pc2.state = "downloads"
    w2 = sw.ScreenWorld(pc2, person=cw.RealPerson(), seed=1); w2.guard = g
    w2.focus = "nasty.exe"; w2.step("run")
    assert not any(d[0] == "dclick" for d in pc2.did) and "위험" in w2.last_control, (pc2.did, w2.last_control)
    w2.focus = "new"; w2.step("follow")
    assert not pc2.did and "모름" in w2.last_control
    w2.focus = "good.exe"; w2.step("run")
    assert pc2.did and pc2.did[-1][0] == "dclick"
    assert {r["파일"] for r in w2.status()["downloads"]} >= {"nasty.exe", "good.exe"}
print("downloaded files checked ok", flush=True)

# 7) the baby lives on the (fake) real screen
import baby
with tempfile.TemporaryDirectory() as td:
    baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
    baby.set_setting("world", "computer")
    sw.make_io = FakePC
    baby.set_setting("screen", True)
    random.seed(4)
    b = baby.Baby()
    b.live(15)
    env = b._active_world()
    assert env.source.kind == "screen"
    assert all(e.get("environment") == "computer:screen" for e in b.episodes if e.get("source") == "simulated_environment")
    assert "바탕화면" in b.read_pages and b.read_pages["바탕화면"]["source"] == "screen:바탕화면", sorted(b.read_pages)
    st = b.screen_status(); assert st["active"] and st["permission"] in ("none", "asked", "yes", "timeout")
    env.permission = "asked"
    assert b.answer_screen_permission(True)["permission"] == "yes"
    b.save()
    c = baby.Baby(); assert c.load_recovering() and c.read_pages == b.read_pages
    baby.set_setting("screen", False)
    assert c._active_world().source.kind == "simulation"
print("baby lives on the screen ok", flush=True)
print("ROUND127_SCREEN_OK", flush=True)
