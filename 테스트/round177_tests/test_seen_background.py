"""들을 때 바탕으로 들리는 낱말은 화면에 보여도 궁금해지지 않음 시험(진행기록 177).

  1. 뜻풀이 화면에 '것'(40 이야기에서 들음)·'바다'(2)·'물'(1)이 보임: 본 뒤 '바다'·'물'은 궁금함이 늘고 '것'은 안 늚(176까지는 '것'도
     늚 — 보일 때마다).
  2. 전에 쌓인 궁금함이 '것' 30, '바다' 1이어도, 그 화면에서 스스로 눈길을 줄 것(가장 궁금한 것)은 '것'이 아님(176까지는 '것').
"""
import pathlib
import random
import tempfile


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


def main():
    results = []
    import baby
    import computer_world as cw
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(77)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.pending = None
        env.person.AWAY_RATE = 0.0
        m, fl = bb._language()
        if not hasattr(fl, "heard_in"):
            fl.heard_in = {}
        for w_, n_ in {"것": 40, "바다": 2, "물": 1}.items():
            fl.heard_in.setdefault(w_, set()).update(f"이야기{i}" for i in range(n_))
        text = "바다 것 물"
        src = env.source
        src.entries["고래"] = {"definition": text, "category": None}
        src.vocab.update({"고래", "바다", "물", "것"})
        src._pages["고래"] = (cw.split_words(text), set())
        src._index.setdefault("고래", set()).add("고래")
        bb.curiosity = {}
        env.step("search", query="고래")
        bb._after_computer_step(env, "search")
        env.focus = "고래"
        env.step("follow")
        vis = list(env.screen.visible())
        before = dict(bb.curiosity)
        bb.read_pages.pop("고래", None)
        env.last_effect = "new"
        bb.curiosity = {}
        bb._after_computer_step(env, "follow")
        cur = dict(bb.curiosity)
        results.append(check(f"보이는 것 {vis} → 궁금함 {cur} (찾기 뒤 {before})",
                             "것" in vis and cur.get("바다", 0) >= 1 and cur.get("물", 0) >= 1 and not cur.get("것")))

        bb.curiosity = {"것": 30, "바다": 1, "물": 1}
        pick = env.choose_focus(bb._computer_interest(env))
        results.append(check(f"궁금함 '것' 30·'바다' 1일 때 그 화면에서 눈길 줄 것: {pick!r}", pick != "것"))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
