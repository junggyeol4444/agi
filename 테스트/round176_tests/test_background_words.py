"""바탕으로 들리는 낱말은 그 말의 다른 낱말과 견줌 시험(진행기록 176).

  끝부분('~이야'·'~가'·'~들이')은 낱말이 아니라 견주지 않는다: 끝부분이 가장 여러 이야기에 나와서, 끝부분까지 견주면 '네'(이야기
  30)가 그 말의 평균(34)보다 적어 바탕으로 안 들렸다(잰 것 174, "공간이야! 맞아, 네가 보는 모든 것들이…").
  1. 그 말의 낱말 '공간'(10)·'모든'(8)·'것'(32)·'네'(30): '네'와 '것'이 바탕 — '공간'은 아님.
  2. 그 말을 듣고 따라 할 다른 낱말을 찾을 때 '네'는 고르지 않음.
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
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(76)
        bb = baby.Baby()
        bb.live(3)
        m, fl = bb._language()
        if not hasattr(fl, "heard_in"):
            fl.heard_in = {}
        talks = {"~이야": 50, "~가": 60, "~들이": 45, "네": 30, "공간": 10, "모든": 8, "것": 32}
        for w_, n_ in talks.items():
            fl.heard_in.setdefault(w_, set()).update(f"이야기{i}" for i in range(n_))
        segs = ["공간", "~이야", "네", "~가", "모든", "것", "~들이"]
        bg = getattr(bb, "_background_pieces", lambda c, s: set())
        got = bg(["네", "것", "공간", "모든"], segs)
        results.append(check(f"바탕으로 들리는 낱말: {sorted(got)}", got == {"네", "것"}))

        m.add_names(["네", "공간", "모든"])
        for t_ in ["사과 시계 책 공 사람 개 것 네 공간", "사과가 좋아", "시계가 좋아", "책이야", "공이야", "사람들이 와",
                   "개들이 와"]:
            m.observe(t_)                          # 끝부분('~가'·'~이야'·'~들이')을 떼어 들을 수 있게
        bb.read_pages["네"] = {"text": "듣는 이를 가리키는 말", "source": "dict", "tick": bb.lived}
        bb.read_pages["공간"] = {"text": "비어 있는 곳", "source": "dict", "tick": bb.lived}
        bb._said_units().update(["공간", "네"])
        bb.own_units = {}
        bb._note_said("공간")
        heard = "공간이야 네가 모든 것들이"
        segs2 = m.segments(heard)
        tgt = bb._echo_target("공간", heard)
        results.append(check(f"'{heard}'({segs2})를 듣고 따라 할 다른 낱말로 '네'를 고르지 않음: {tgt!r}",
                             segs2 == segs and tgt != "네"))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
