"""⑧ 재 보고 고친 것 시험(2026-12-15, 사용자 "알아서 수정해").

  1. 낱말만 올려 묻기('사과?')는 들은 묻는 말투가 생겨도 늘 고를 수 있고 대답이 왔나로 같이 배운다. 묻는 말투가 다 안 통하면
     (사람이 '응?') 낱말만 올려 묻기를 많이 고른다. 배운 것은 저장된다.
  2. 가짜 부모(시험용 SimPerson)는 귀띔한 걸 아기가 안 하면 걸음마다 되풀이하지 않고 HINT_GAP걸음 기다렸다 같은 말을 다시 한다.
     기다리는 동안 아기가 하면 그 걸음에 알아챈다(다음 귀띔은 HINT_GAP 뒤). 화면이 바뀌어 못 하게 되면 지금 화면에서 새로 귀띔.
  3. (2026-12-15 사람 순서로) 가짜 부모는 이야기 뒤 아기 차례를 MENTION_WAIT걸음만 기다리고 그 뒤엔 먼저 말을 꺼낼 수 있다.
     이야기는 TOPIC_MEMORY걸음 기억해 찾아 보이면 알아봐 준다. 이야깃거리는 눈에 띄는 이름·사전 낱말만.
"""
import random

import computer_world as cw
import language_learning as ll


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


ENTRIES = [{"word": "사과", "definition": "사과나무의 열매.", "category": "과일"},
           {"word": "배", "definition": "배나무의 열매.", "category": "과일"},
           {"word": "바다", "definition": "짠물이 넓게 있는 곳.", "category": "자연"}]


def part_word_question():
    out = []
    import baby
    b = baby.reset_baby()
    f = b._language()[1]
    first = f.choose_question()
    q, fr = b._compose_question("사과")
    out.append(check(f"묻는 말투를 아직 모름 → 낱말만 올려 묻기 '{q}'({fr})", first == ll.WORD_Q and q == "사과?" and fr == ll.WORD_Q))
    # 물음꼴로 들은 말투(진행기록 130) → 말해 본 낱말이 50개가 된 뒤 묻는 말투로 씀(132). 그걸로 물었더니 못 알아들음,
    # 낱말만 올려 물었더니 대답 옴
    for i in range(ll.VOCAB_FOR_COMBINING):
        f.produced[f"낱말{i}"] += 1
    f.note_question("_ 어디 있어")
    frames = f.question_frames()
    for _ in range(8):
        f.learn_ask("_ 어디 있어", False)
        f.learn_ask(ll.WORD_Q, True)
    f.rng = random.Random(5)
    picks = [f.choose_question() for _ in range(300)]
    share = picks.count(ll.WORD_Q) / len(picks)
    out.append(check(f"묻는 말투가 안 통하면 낱말만 올려 묻기를 고름: 묻는 말투 {frames}, 300번 중 {share:.0%}",
                     "_ 어디 있어" in frames and share > 0.8))
    # 거꾸로 묻는 말투가 더 잘 통하고 많이 들었으면 그걸 고름(낱말만 올려 묻기가 늘 이기는 건 아님)
    g = ll.FrameLearner(rng=random.Random(6))
    for i in range(ll.VOCAB_FOR_COMBINING):
        g.produced[f"낱말{i}"] += 1
    for _ in range(3):
        g.note_question("_ ~가 뭐야")
    for _ in range(20):
        g.learn_ask("_ ~가 뭐야", True)
    for _ in range(5):
        g.learn_ask(ll.WORD_Q, True)
        g.learn_ask(ll.WORD_Q, False)
    picks2 = [g.choose_question() for _ in range(300)]
    out.append(check(f"묻는 말투가 더 잘 통하고 세 번 들었으면 그걸 고름: 300번 중 {picks2.count('_ ~가 뭐야') / 300:.0%}",
                     picks2.count("_ ~가 뭐야") > 0.75 * 300))
    import json
    d = json.loads(json.dumps(f.snapshot(), ensure_ascii=False))       # 기억 파일에 쓰고 읽은 것처럼
    f2 = ll.FrameLearner()
    f2.restore(d)
    out.append(check(f"저장: {f2.ask_values.get(ll.WORD_Q)}", f2.ask_values.get(ll.WORD_Q) == f.ask_values[ll.WORD_Q]))
    return out


def part_hint_spacing():
    out = []
    env = cw.ComputerWorld(cw.SimSource(ENTRIES), seed=3, files=cw.SimFiles(ENTRIES))
    p = env.person
    home = env._home()
    pend = {"intent": "file_request", "word": "사과", "age": p.HINT_AFTER}
    p.pending = pend
    said = []
    first = p._maybe_hint(home, pend)
    said.append((pend["age"], first and first["text"]))
    for _ in range(2 * p.HINT_GAP + 2):
        pend["age"] += 1
        r = p._maybe_hint(home, pend)
        said.append((pend["age"], r and r["text"]))
    texts = [t for _, t in said if t]
    ages = [a for a, t in said if t]
    gaps = [b_ - a_ for a_, b_ in zip(ages, ages[1:])]
    out.append(check(f"안 하면 기다렸다 같은 말 다시: {said}",
                     first is not None and len(set(texts)) == 1 and len(texts) >= 2
                     and all(g >= p.HINT_GAP for g in gaps)))
    # 기다리는 동안 했으면 그 걸음에 알아챔(되풀이 안 함), 다음 귀띔은 HINT_GAP 뒤
    env2 = cw.ComputerWorld(cw.SimSource(ENTRIES), seed=3, files=cw.SimFiles(ENTRIES))
    p2 = env2.person
    home2 = env2._home()
    pend2 = {"intent": "folder_request", "word": "과일", "path": "과일", "age": p2.HINT_AFTER}   # 다음 할 것: 내파일 열기
    p2.pending = pend2
    h = p2._maybe_hint(home2, pend2)
    pend2["age"] += 1
    wait = p2._maybe_hint(home2, pend2)                  # 아직 안 함: 기다림
    folder = env2._open_folder("")                      # 아기가 귀띔대로 내파일을 열었다
    pend2["age"] += 1
    noticed = p2._maybe_hint(folder, pend2)
    out.append(check(f"기다리는 동안 하면 알아챔: 귀띔 '{h and h['text']}', 다음 걸음 {wait}, 한 뒤 {noticed}, "
                     f"화면 {folder.kind}:{folder.title}, 다음 귀띔 걸음 {pend2.get('next_hint')}",
                     h is not None and wait is None and noticed is None and pend2["hint"].get("checked")
                     and pend2.get("next_hint") == pend2["age"] + p2.HINT_GAP))
    return out


def part_mention_wait():
    """3. 가짜 부모: 이야기(이름 붙이기·받아 주기) 뒤 아기 차례는 MENTION_WAIT걸음만 기다림 — 그 뒤엔 먼저 말을 꺼낼 수
    있음. 이야기는 TOPIC_MEMORY걸음 기억해서 아기가 그걸 찾아 보이면 알아봐 줌. 이야깃거리는 눈에 띄는 이름·사전 낱말만
    ('뭐라고'·'응'·'몰라' 같은 말이나 화면 글의 아무 낱말은 아님)."""
    out = []
    env = cw.ComputerWorld(cw.SimSource(ENTRIES), seed=4, files=cw.SimFiles(ENTRIES))
    p = env.person
    p.AWAY_RATE = 0.0
    home = env._home()
    p.pending = {"intent": "mention", "word": "사과", "age": 0, "label": True}
    ends = []
    for _ in range(p.MENTION_WAIT):
        p._heard = None
        r = p.maybe_talk(home)
        ends.append(p.pending is None)
    p.talk_rate = 1.0
    p._heard = None
    nxt = p.maybe_talk(home)                              # 기다림이 끝났으니 먼저 말을 꺼냄
    out.append(check(f"이야기 뒤 {p.MENTION_WAIT}걸음만 기다림({ends}), 그 뒤 먼저 말 꺼냄: {nxt and nxt.get('text')}",
                     ends == [False] * (p.MENTION_WAIT - 1) + [True] and nxt is not None and nxt.get("text")))
    # 기다림이 끝난 이야기를 아기가 찾아 보임 → 알아봐 줌
    env2 = cw.ComputerWorld(cw.SimSource(ENTRIES), seed=4, files=cw.SimFiles(ENTRIES))
    q = env2.person
    q.AWAY_RATE = 0.0
    q.talk_rate = 0.0                                     # 먼저 말 꺼내지 않게(알아봐 주는 것만 봄)
    q.pending = {"intent": "mention", "word": "사과", "age": 0, "label": True}
    for _ in range(q.MENTION_WAIT + 1):
        q._heard = None
        q.maybe_talk(env2._home())
    page = cw.Screen("page", "사과", ["사과", "사과나무의", "열매"], set())
    q._heard = None
    q.talk_rate = 0.2
    found = q.maybe_talk(page)
    out.append(check(f"기다림이 끝난 뒤 찾아 보이면 알아봐 줌: {found and found.get('text')}, 이어 기다림 {q.pending}",
                     found is not None and found["text"] in {f("사과") for f in cw.FOUND_SAYINGS}
                     and (q.pending or {}).get("word") == "사과"))
    # 이야깃거리
    t = [p._topic_of(x, page) for x in ("뭐라고?", "사과 뭐라고", "응, 몰라", "열매")]
    out.append(check(f"이야깃거리: '뭐라고?' {t[0]}, '사과 뭐라고' {t[1]}, '응, 몰라' {t[2]}, 글 속 낱말 '열매' {t[3]}",
                     t == [None, "사과", None, None]))
    return out


def main():
    out = part_word_question() + part_hint_spacing() + part_mention_wait()
    print(f"{sum(out)}/{len(out)} 통과")
    return 0 if all(out) else 1


if __name__ == "__main__":
    raise SystemExit(main())
