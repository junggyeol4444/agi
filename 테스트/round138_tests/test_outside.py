"""밖 — 다시 짜기 ⑦(아기_성장_조사와_재설계안.txt 4장), 2026-12-14 사용자 "이대로 만들기".

  사람 아이는 어른과 같이 밖에 나가고, 혼자서는 가도 되는 곳에만 간다. 아기도:
  1. 밖(진짜 화면·인터넷) 스위치는 사용자가 켠다. 켜기 전엔 집, 켜면 같이 나가고 집은 그대로 남는다.
  2. 사이트에서 사용자가 무언가 한 지 10분 안이면 같이 있는 것 — 밖에 머문다.
  3. 10분 넘게 아무것도 안 하고 혼자 가도 되는 곳도 없으면 집으로. 집 화면은 나가기 전 그대로.
  4. 혼자 가도 되는 곳(사용자가 넣음, 처음엔 없음)에 있으면 혼자서도 머물고, 다른 곳에 가 있으면 집으로.
  5. 캡차에서 막히면 집으로, 사용자가 사이트에서 무언가 하면 다시 같이 나감.
  6. 멈춤(마우스를 구석으로)이면 집으로, 사이트에서 무언가 해도 안 나가고 화면 설정을 다시 켜야 나감.
  7. 사람이 쓰는 중이면 묻고 기다리는 것은 막힌 게 아님(10분 묻기 규칙 그대로) — 밖에 머문다.
  8. 나가 있을 때 저장했다 다시 켜도 집 상태 그대로.
  9. 사이트: 혼자 가도 되는 곳 넣기·빼기, 집인지 밖인지 보임.
진짜 화면·마우스·키보드는 건드리지 않는다(가짜 PC).
"""
import pathlib
import random
import tempfile
import time


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


class FailSafeException(Exception):
    pass


class FakePC:
    SCREENS = {
        "desktop": ("바탕화면", ["메모장", "휴지통", "문서"]),
        "notepad": ("제목 없음 - 메모장", ["파일", "편집", "서식"]),
        "captcha": ("로그인", ["로봇이", "아닙니다", "확인"]),
    }

    def __init__(self):
        self.state, self.prev = "desktop", []
        self.t, self.idle = 1000.0, 10_000.0
        self.did, self.missing, self.fail = [], [], False

    def now(self): return self.t
    def sleep(self, s): self.t += s
    def idle_seconds(self): return self.idle
    def capture(self): return "image"
    def active_title(self): return self.SCREENS[self.state][0]
    def read_text(self, img):
        return [(w, 100 * i, 50, 40, 20) for i, w in enumerate(self.SCREENS[self.state][1])]
    def click(self, x, y, double=False):
        if self.fail:
            raise FailSafeException("corner")
        self.did.append(("click", x, y))
    def scroll(self, n): self.did.append(("scroll", n))
    def hotkey(self, *k): self.did.append(("hotkey",) + k)
    def press(self, k): self.did.append(("press", k))
    def type_text(self, t): self.did.append(("type", t))


class NoEvents:
    missing = ["시험에선 사람 보기 안 씀"]


def ago(b, baby, sec):
    """사용자가 마지막으로 사이트에서 한 때를 sec초 전으로."""
    b._user_seen_at = time.time() - sec
    baby._OUT_SWITCH_AT = time.time() - sec


def main():
    results = []
    import baby
    import screen_world as sw
    import person_watch as pw
    pc = FakePC()
    sw.make_io = lambda: pc
    pw.make_events = lambda io=None: NoEvents()
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("screen", False)
        baby.set_setting("internet", False)
        random.seed(11)
        b = baby.Baby()
        b.live(30)
        home = b._active_world()
        home_snap = home.snapshot()

        # 1. 스위치를 켜면 같이 나가고 집은 그대로 남음
        baby.set_setting("screen", True)
        env = b._active_world()
        results.append(check(f"1. 켜기 전엔 집, 켜면 밖({env.source.kind}), 집은 따로 남음",
                             home.source.kind == "simulation" and env.source.kind == "screen" and b._home_env is home))

        # 2. 10분 안이면 같이 있는 것
        b.live(5)
        ago(b, baby, 9 * 60)
        results.append(check("2. 사용자가 9분 전에 무언가 했으면 밖에 머묾", b._active_world().source.kind == "screen"))

        # 3. 10분 넘게 아무것도 안 하고 혼자 가도 되는 곳 없음 → 집, 집 그대로
        ago(b, baby, 11 * 60)
        back = b._active_world()
        same = back is home and back.snapshot()["screen"] == home_snap["screen"] and back.snapshot()["history"] == home_snap["history"]
        results.append(check(f"3. 10분 넘게 없으면 집으로, 집 화면 그대로({back.screen.title}) — {b.out_why}",
                             same and "10분" in (b.out_why or "") and any("집으로 돌아옴" in l for l in b.computer_log[-3:])))

        # 4. 혼자 가도 되는 곳
        b.set_outside_place("메모장")                       # 사이트에서 넣음 = 사용자가 한 일
        env = b._active_world()
        pc.state = "notepad"; env.step("wait")
        ago(b, baby, 11 * 60)
        stay = b._active_world() is env
        pc.state = "desktop"; env.step("wait")
        gone = b._active_world().source.kind == "simulation"
        results.append(check(f"4. 혼자일 때 메모장(넣어 둔 곳)엔 머물고, 바탕화면으로 가면 집으로 — {b.out_why}",
                             env.source.kind == "screen" and stay and gone and "혼자 가도 되는 곳" in (b.out_why or "")))

        # 5. 캡차에서 막히면 집으로, 사이트에서 무언가 하면 다시 나감
        b.note_user_here()
        env = b._active_world()
        pc.state = "captcha"; env.step("wait")
        h1 = b._active_world().source.kind
        h2 = b._active_world().source.kind
        why5 = b.out_why
        pc.state = "desktop"
        b._out_stuck_at -= 1
        b.note_user_here()
        o = b._active_world().source.kind
        results.append(check(f"5. 캡차면 집으로({why5}), 사이트에서 무언가 하면 다시 밖",
                             env.blocked == "captcha" and h1 == h2 == "simulation" and "캡차" in (why5 or "") and o == "screen"))

        # 6. 멈춤이면 화면 설정을 다시 켜야 나감
        env = b._active_world()
        pc.fail = True; env.focus = "메모장"; env.step("follow"); pc.fail = False
        h1 = b._active_world().source.kind
        b.note_user_here()
        h2 = b._active_world().source.kind
        why6 = b.out_why
        baby.set_setting("screen", False); baby.set_setting("screen", True)
        o = b._active_world()
        results.append(check(f"6. 멈춤이면 집으로, 사이트에서 무언가 해도 집({why6}), 화면 설정을 다시 켜면 밖",
                             bool(env.stopped) and h1 == h2 == "simulation" and "멈춤" in (why6 or "")
                             and o.source.kind == "screen" and not o.stopped))

        # 7. 사람이 쓰는 중: 묻고 기다리는 건 막힌 게 아님
        env = o
        pc.t += 5; pc.idle = 1.0
        n = len(pc.did)
        env.focus = "메모장"; env.step("follow")
        still = b._active_world() is env
        results.append(check(f"7. 사람이 쓰는 중이면 묻고({env.permission}) 기다림 — 밖에 머묾",
                             env.permission == "asked" and len(pc.did) == n and still))
        pc.idle = 10_000.0

        # 8. 나가 있을 때 저장했다 다시 켜도 집 그대로
        home_now = b._home_env.snapshot()
        b.save()
        b._close_long_memory()
        c = baby.Baby()
        ok_load = c.load_recovering()
        out_c = c._active_world()
        same_home = c._home_env is not None and c._home_env.snapshot()["screen"] == home_now["screen"]
        baby.set_setting("screen", False)
        h = c._active_world()
        results.append(check(f"8. 나가 있을 때 저장했다 다시 켜도 집 그대로({h.screen.title})",
                             ok_load and out_c.source.kind == "screen" and same_home
                             and h.snapshot()["screen"] == home_now["screen"]))

        # 9. 사이트
        v1 = c.site_view()["outside"]
        c.set_outside_place("example.com")
        v2 = c.set_outside_place("메모장", add=False)
        html = (pathlib.Path(baby.__file__).parent / "index.html")
        ui = (not html.exists()) or "/outside_places" in html.read_text(encoding="utf-8")
        results.append(check(f"9. 사이트: 지금 {v1['where']}, 혼자 가도 되는 곳 {v1['places']} → {v2['places']}",
                             v1["where"] == "집" and v1["places"] == ["메모장"] and v2["places"] == ["example.com"] and ui))
        c._close_long_memory()

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
