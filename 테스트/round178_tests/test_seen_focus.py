"""들을 때 바탕으로 들리는 낱말엔 화면에서도 눈길이 가지 않음 시험(진행기록 178).

  새로 연 뜻풀이 화면('고래': 것 바다 물)에서 아직 아무것도 궁금하지 않을 때(궁금함 0): '것'(40 이야기에서 들음)엔 눈길이 안 가고
  '바다'·'물' 쪽으로 감. 177은 쌓인 궁금함만 빼서, 모두 궁금함이 없으면 '것'도 누를 수 있음·새로움이 같아 앞에 있는 '것'에 눈길이 감.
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
        random.seed(78)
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
        text = "것 바다 물"
        src = env.source
        src.entries["고래"] = {"definition": text, "category": None}
        src.vocab.update({"고래", "바다", "물", "것"})
        src._pages["고래"] = (cw.split_words(text), set())
        src._index.setdefault("고래", set()).add("고래")
        env.step("search", query="고래")
        bb._after_computer_step(env, "search")
        env.focus = "고래"
        env.step("follow")
        bb._after_computer_step(env, "follow")
        vis = list(env.screen.visible())
        bb.curiosity = {}
        it = bb._computer_interest(env)
        scores = {w_: round(it(w_), 3) for w_ in ("고래", "것", "바다", "물")}
        pick = env.choose_focus(it)
        results.append(check(f"보이는 것 {vis}, 눈길 줄 만함 {scores} → 눈길 {pick!r}",
                             "것" in vis and pick in ("바다", "물") and scores["것"] < min(scores["바다"], scores["물"])))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
