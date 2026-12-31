"""혼자 서지 못하는 조각엔 눈길·궁금함이 안 감 시험(진행기록 168).

  1. 사람 말에서 되풀이해 들은 줄기('있' — 사전 낱말이 아님, 166)는 마주쳐도 궁금해지지 않음(사전 낱말 '나무'는 궁금해짐).
  2. 하던 이야기가 '있'이었어도(아기가 '있'을 말함) 줄기만 든 말('있어')엔 눈길이 가지 않음 — 무엇에 대한 말인지 없음
     (167까지는 하던 이야기로 '있'을 붙잡음).
  3. 줄기와 이름말이 같이 든 말('나무 있어')에선 이름말에 눈길이 감.
"""
import pathlib
import random
import tempfile

import language_learning as ll


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


SPLIT = {"있어": ["있", "~어"], "있네": ["있", "~네"], "나무가": ["나무", "~가"], "있구나": ["있", "~구나"]}


def main():
    results = []
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(68)
        bb = baby.Baby()
        bb.live(3)
        env = bb._active_world()
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        m, f = bb._language()
        real_segments = m.segments

        def segs(text, _r=real_segments):
            toks = str(text or "").split()
            if toks and all(t in SPLIT or t in ("나무", "있") for t in toks):
                return [s for t in toks for s in SPLIT.get(t, [t])]
            return _r(text)
        m.segments = segs
        bound = getattr(bb, "_bound_piece", lambda s: None)
        for heard in ("나무가 있어", "나무가 있네"):
            m.observe(heard)
            f.hear_units(m.segments(heard))
        bb.curiosity = {}
        bb._wonder("있")
        bb._wonder("나무")
        results.append(check(f"줄기는 궁금해지지 않음: '있' {bb.curiosity.get('있')} / '나무' {bb.curiosity.get('나무')} "
                             f"(혼자 서지 못함 {bound('있')}, '나무' 사전 낱말 {'나무' in m.prior})",
                             not bb.curiosity.get("있") and bb.curiosity.get("나무")))
        bb._responses_for = lambda *a, **k: [ll.JUST]
        bb.lived += 1
        bb.pending_utterance = {"word": "있", "source": "ollama", "tick": bb.lived}
        r = bb._hear_utterance("있어", "ollama", env)
        results.append(check(f"줄기만 든 말엔 눈길이 안 감: {r.get('mind')} / {r.get('source')}",
                             r.get("mind") == "무엇에 대한 말인지 없음"))
        bb.pending_utterance = {}
        bb.read_pages["나무"] = {"text": "나무", "source": "dict", "tick": bb.lived}   # 읽어서 아는 것
        bb.lived += 1
        bb._hear_utterance("나무 있어", "ollama", env)
        word2 = (bb.pending_utterance or {}).get("word")
        results.append(check(f"줄기와 이름말이 같이 들면 이름말에: '{word2}'", word2 == "나무"))
        m.segments = real_segments
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
