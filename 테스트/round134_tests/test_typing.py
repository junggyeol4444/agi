"""글자 치기 시험 — 집(시뮬)의 메모장: 켜서 그 말을 쳐 넣는다(집_설계안.txt 단계 ②의 첫 조각, 2026-12-09).

  사람은 컴퓨터에서 보고 누르기만 하지 않고 글을 쓴다(사용자: "사람이 프로그램만 열어? 아니잖아"). 몸에 '글자 치기'(키보드)를
  더했다: 앞 창이 메모장이면 마음에 둔 말을 치고 Enter. 바탕화면·폴더에선 그 이름의 아이콘이 골라지고(윈도우처럼), 글자를 받을
  칸이 없는 곳(브라우저 글·프로그램 창)에선 아무 일 없음. 밖(사용자 PC)에선 사용자 허락 전까지 치지 않는다.

  1. 세상: 바탕화면에 '메모장.exe' 바로가기, 두 번 누르면 '제목 없음' 메모장이 뜨고, 치면 그 말이 창에 들어감(화면이 바뀜).
     페이지에서 치면 아무 일 없음, 바탕화면에서 치면 그 아이콘이 골라짐.
  2. 사람: '적어 줘' 부탁의 길 — 바탕화면이면 메모장을 열라고, 메모장이면 그 말을 치라고. 메모장에 그 말을 쳐야 이뤄진 것
     (이미 있던 글에 그 말이 든 문서를 연 건 아님).
  3. 아기: 들은 말에 '몸:글자 치기'로 반응하면 그 말을 친다 → 사람이 고마워함(그 말의 글쇠를 끄적이며 익힌 뒤 — ⑤).
  4. 밖: 글자 치기는 키보드를 쓰지 않음(허락 전).
"""
import pathlib
import random
import tempfile


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


class FakeIO:
    """밖(진짜 화면) 흉내: 무엇을 눌렀고 쳤는지 적는다."""
    missing = []

    def __init__(self):
        self.did = []
        self.t = 1000.0

    def now(self): return self.t
    def sleep(self, s): self.t += s
    def idle_seconds(self): return 10_000.0
    def capture(self): return "image"
    def active_title(self): return "제목 없음 - 메모장"
    def read_text(self, img): return [("제목", 0, 50, 40, 20), ("없음", 50, 50, 40, 20)]
    def click(self, x, y, double=False): self.did.append(("click", x, y))
    def scroll(self, n): self.did.append(("scroll", n))
    def hotkey(self, *k): self.did.append(("hotkey",) + k)
    def press(self, k): self.did.append(("press", k))
    def type_text(self, t): self.did.append(("type", t))


def main():
    results = []
    import computer_world as cw
    entries = [{"word": "사과", "definition": "둥글고 빨간 과일", "category": "음식"},
               {"word": "바다", "definition": "넓고 짠 물", "category": "자연"}]
    src = cw.SimSource(entries)
    files = cw.SimFiles(entries)
    p = cw.SimPerson(src, random.Random(5))
    p.files = files
    p.talk_rate = 0.0
    w = cw.ComputerWorld(src, person=p, seed=5, files=files)
    desk = list(w.screen.words)
    w.focus = "메모장.exe"
    w.step("run")
    note = (w.screen.kind, w.screen.title, w.screen.source)
    w.focus = "바다"
    obs, *_ = w.step("type")
    typed = list(w.screen.typed)
    results.append(check(f"바탕화면 {desk} → 메모장 두 번 누름 → {note}, '바다'를 치니 {typed} {w.screen.visible()} ({obs[1]})",
                         "메모장.exe" in desk and note == ("file", cw.NEW_NOTE, "note:") and typed == ["바다"]
                         and "바다" in w.screen.visible() and obs[1] == "chg:new"))
    w.step("home")
    w.focus = cw.DICT_PROGRAM                     # 집엔 인터넷이 없고 사전이 있다(2026-12-09)
    w.step("run")
    w.focus = "사과"
    w.step("follow")
    obs2, *_ = w.step("type")
    w.step("home")
    w.focus = "시계"
    w.step("type")
    results.append(check(f"페이지에서 치면 그대로({obs2[1]}), 바탕화면에서 '시계'를 치면 그 아이콘이 골라짐({w.selected})",
                         obs2[1] == "chg:same" and w.selected == "시계.exe"))

    # 2. 사람
    ask = {"intent": "write_request", "word": "바다", "age": 0}
    home = w._home()
    a = p._next_step(home, ask)
    blank = w._launch("프로그램/메모장.exe")
    b = p._next_step(blank, ask)
    doc = w._open_file(next(x for x in files.files if x.endswith("바다.txt")))
    before_typing = p._satisfied(doc, ask)
    blank.typed.append("바다")
    results.append(check(f"적어 달라는 부탁: 바탕화면에서 {a[:2]}, 메모장에서 {b[:2]}; 그 말이 든 문서를 연 건 안 됨({before_typing}), "
                         f"메모장에 쳐 넣으면 됨({p._satisfied(blank, ask)})",
                         a[:2] == ("run", "메모장.exe") and b[:2] == ("type", "바다") and before_typing is False
                         and p._satisfied(blank, ask) is True))

    # 3. 아기: 들은 말에 글자 치기로 반응
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(9)
        bb = baby.Baby()
        bb.live(3)
        env = bb._env
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        word = sorted(env.source.titles())[0]
        env.screen = env._launch("프로그램/메모장.exe")
        # 손은 처음엔 글쇠를 모른다(⑤ 끄적이기, 2026-12-14): 메모장에서 끄적여 그 말의 글자들을 익힌 뒤에 본다
        need = set(cw.jamo_seq(word))
        for _ in range(3000):
            if need <= set(bb._known_keys()):
                break
            env.type_keys = bb._hand_keys_for(None, env)
            env.focus = None
            env.step("type")
            bb._learn_hand(env, None)
        env.screen = env._launch("프로그램/메모장.exe")
        m, fl = bb._language()
        m.add_names([word])
        # 아기가 사전에서 본 적 있는 낱말로 함 — 가리킨 것·같이 보는 것·아는 것이 아닌 말은 붙잡지 않음(진행기록 143)
        bb._maps()["seen"].setdefault("사전:결과", {})[word] = [1, 0]
        env.person.pending = {"intent": "write_request", "word": word, "age": 0}
        bb.pending_utterance = {}
        choose = fl.choose
        fl.choose = lambda frame, allowed=None, **kw: "몸:글자 치기"
        bb._hear_utterance(f"{word} 적어 줘", "simulation", env)
        fl.choose = choose
        events = []
        for _ in range(3):
            bb.live_one()
            events.append(getattr(env, "last_event", None))
        said = [e.get("text") for e in events if e]
        results.append(check(f"아기: '{word} 적어 줘'에 글자 치기 → 메모장에 {env.screen.typed if env.screen.kind == 'file' else None}, "
                             f"사람 {said}",
                             any(t in ("고마워", "맞아", "잘했어", "그래 그거야") for t in said)))

    # 4. 밖: 글자 치기는 키보드를 쓰지 않음(허락 전)
    import screen_world as sw
    io = FakeIO()
    outside = sw.ScreenWorld(io, person=cw.RealPerson(), seed=1)
    outside.focus = "안녕"
    outside.step("type")
    results.append(check(f"밖에서 글자 치기: 키보드를 안 씀 {io.did}", not any(d[0] in ("type", "press", "hotkey") for d in io.did)))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
