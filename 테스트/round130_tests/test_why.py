"""'왜' 묻기 시험 — 시뮬 세상, 임시 기억, 인터넷 없음. '왜'는 아기에게 미리 넣지 않는다.

  1. (세상 쪽) 시뮬 사람은 까닭이 든 말에 대해 가끔 '왜'를 묻고, 아기가 '몰라' 하면 까닭 문장만 알려 준다.
     아기가 '왜'로 물으면 까닭만 대답한다.
  2. 아기는 말투마다 '답이 설명의 얼마만큼이었나'를 겪어서 적는다 → 일부만 오던 질문 말투 = 까닭을 묻는 말투.
  3. 놀라면, 까닭을 묻는 말투를 배웠을 때 사람에게 그 말투로 묻고, 들은 대답을 놀란 기록에 '까닭'으로 남긴다.
     짐작(가설)이 틀렸을 때도 묻고 가설에 남긴다.
  4. 살면서 시뮬 사람이 '왜'를 묻는 일이 실제로 생긴다. 저장 후에도 그대로.
"""
import pathlib
import random
import tempfile
from collections import Counter

import baby
import computer_world as cw
import language_learning as ll


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


PAGES = {
    "고래": "고래는 바다에 사는 포유류이다. 숨을 쉬어야 하기 때문에 물 위로 올라온다.",
    "곰": "곰은 숲에 사는 큰 동물이다. 겨울에는 먹이가 없기 때문에 겨울잠을 잔다.",
    "연필": "연필은 글씨를 쓰는 도구이다.",
}


def add_pages(src):
    for t, text in PAGES.items():
        src.entries[t] = {"definition": text, "category": None}
        src.vocab.add(t)
        src._pages[t] = (cw.split_words(text), set())
        src._index.setdefault(t, set()).add(t)


def read(b, env, t):
    env.step("search", query=t)
    b._after_computer_step(env, "search")
    env.focus = t
    env.step("follow")
    b._after_computer_step(env, "follow")


def main():
    results = []
    src = cw.SimSource([])
    add_pages(src)
    sp = cw.SimPerson(src, random.Random(1))
    results.append(check("(세상) 까닭 문장 찾기", sp.reason_of("고래") == "숨을 쉬어야 하기 때문에 물 위로 올라온다."
                         and sp.reason_of("연필") is None))
    a = sp.answer_to("고래는 왜 그래?", "고래")
    results.append(check("(세상) '왜'로 물으면 까닭만 대답", a["text"] == sp.reason_of("고래") and a.get("why")
                         and sp.understands("고래는 왜 그래?", "고래")))
    sp.pending = {"intent": "why", "word": "곰", "age": 0}
    sp.hear("몰라")
    ev = sp.maybe_talk(cw.Screen("home", None, [], ()))
    results.append(check("(세상) '왜'에 몰라 하면 까닭 문장만 알려 줌", ev["type"] == "teach" and ev["text"] == sp.reason_of("곰")))

    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(23)
        b = baby.Baby()
        b.live(3)
        env = b._active_world()
        env.person.talk_rate = 0.0
        env.person.pending = None
        add_pages(env.source)
        for t in PAGES:
            read(b, env, t)
        m, f = b._language()
        # 사람이 '왜'로 물었고 → 아기가 몰라 → 사람이 까닭만 알려 줌: 답의 모양(설명의 일부)을 적는다
        b._hear_utterance("곰 왜 그런 거야?", "simulation", env)      # (어린 아기는 아직 '곰은'을 못 나눔)
        pend = b.pending_utterance
        frame = pend.get("frame")
        pend["did"][-1][1] = ll.SAY_DUNNO                              # 아기가 '몰라'라고 함
        # 사람이 곧바로 까닭만 알려 줌 — 그냥 사람 말로 들음(진행기록 142): 모른다고 한 뒤 이어 준 말이라 그 말투의 답 모양을 적음
        b._hear_utterance(cw.SimPerson(env.source, random.Random(0)).reason_of("곰"), "simulation", env)
        shape = (b.frame_shapes.get(frame) or [None])[-1]
        results.append(check("아기가 말투마다 답의 모양(설명의 얼마만큼)을 적음", frame and shape is not None and shape < 0.6))
        # 사람이 그 말투로 여러 번 물어 왔다(대답하는 게 맞았던 말투) — 묻는 말투로 배운 상태(물음 꼴은 되풀이해 들어야
        # 다른 낱말에 써 봄 — 진행기록 135: 한 번 더 들은 것으로)
        f.values[frame]["말:읽은 것"] = [5.0, 1.0]
        f.hear_units(m.segments("곰 왜 그런 거야?"))
        f.note_question(frame)
        b.frame_shapes[frame] = [0.3, 0.4, 0.35]
        results.append(check("일부만 오던 질문 말투 = 까닭을 묻는 말투(겪어서 앎)", b._why_frames()[:1] == [frame]))

        # 놀람 → 까닭을 물음 → 들은 대답을 까닭으로 남김
        # (앞에서 들은 '곰 왜 그런 거야?'에 몸으로 반응하려던 게 남아 있으면 그걸 먼저 한다 — 이 시험과 상관없어 지운다.
        #  몸 동작에 '글자 치기'가 늘어 고르는 게 달라지며 드러남, 2026-12-09)
        b._body_next = None
        key = ("k2",)
        b.memory[key] = Counter()
        b._where_before = ("홈", "고래")
        b.current_goal = {}
        b._notice_surprise(env, "follow", {"alternatives": [{"weight": 0.9, "signal": ("scr:page",)}]}, 0.0,
                           ("scr:error",), key)
        results.append(check("놀라면 까닭을 물으려 함", (getattr(b, "_why_next", None) or {}).get("word") == "고래"))
        n = len(b.computer_log)
        b.live(1)
        rec = b.surprise_state["log"][-1]
        asked = env.screen.kind == "answer" or any("까닭을 물어봄" in line for line in b.computer_log[n:])
        results.append(check("배운 말투로 '왜'를 묻고 들은 대답을 까닭으로 남김", asked
                             and rec.get("까닭(물어서 들은 것)") == PAGES["고래"].split(". ")[1]))

        # 짐작(가설)이 틀렸을 때도 까닭을 물음
        hb = b._hypotheses()
        h = hb.propose_member("곰", "무리X", "탈것", 0.2, b.lived)
        h["status"] = "틀렸음"
        b._why_after_wrong(h)
        n = len(b.computer_log)
        b.current_goal = {}
        b.live(1)
        results.append(check("짐작이 틀렸을 때도 까닭을 묻고 가설에 남김",
                             h.get("까닭(물어서 들은 것)") == PAGES["곰"].split(". ")[1]))

        # 살면서: 시뮬 사람이 '왜'를 묻는 일이 실제로 생김
        env.person.talk_rate = 0.5
        heard_why = 0
        for _ in range(60):
            b.live(5)
            heard_why = sum(1 for line in b.computer_log if "왜" in line)
            if heard_why:
                break
        results.append(check("살면서 사람이 '왜'를 묻는 일이 생김", heard_why >= 1))
        b.save()
        b._close_long_memory()
        c = baby.Baby()
        c.load_recovering()
        results.append(check("저장 후에도 말투의 답 모양 그대로", c.frame_shapes == b.frame_shapes))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
