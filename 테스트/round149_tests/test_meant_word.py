"""Round 149: 끝까지 붙여 말한 낱말을 가짜 부모가 알아듣고 맞는 꼴로 되짚어 대답(진행기록 133).

  1. '사전이?'·'사전이야?'·'바탕화면으로?'는 '사전'·'바탕화면'으로 알아듣고 '사전? …'으로 대답, 표제어는 그대로,
     없는 말은 '몰라'
  2. 세상의 묻기에서도: 아기가 '사전이?'라고 물으면 대답 화면에 '사전'이 들어 있고 눌러 볼 수 있음
"""
import random

import computer_world as cw

ENTRIES = [{"word": "사전", "definition": "낱말을 모아 풀이한 책.", "category": "책"},
           {"word": "바탕화면", "definition": "컴퓨터 첫 화면.", "category": "컴퓨터"}]


def check(name, cond):
    print(("통과 " if cond else "실패 ") + name, flush=True)
    return bool(cond)


def part_person():
    p = cw.SimPerson(cw.SimSource(ENTRIES), random.Random(2), unknown_rate=0.0, wrong_rate=0.0)
    got = {t: p.answer(t)["text"] for t in ("사전", "사전이", "사전이야", "바탕화면으로", "없는말이")}
    want = {"사전": "낱말을 모아 풀이한 책.", "사전이": "사전? 낱말을 모아 풀이한 책.",
            "사전이야": "사전? 낱말을 모아 풀이한 책.", "바탕화면으로": "바탕화면? 컴퓨터 첫 화면.", "없는말이": "몰라"}
    return [check(f"끝까지 붙여 말한 낱말: {got}", got == want)]


def part_world():
    w = cw.ComputerWorld(cw.SimSource(ENTRIES), seed=3)
    w.person.unknown_rate = 0.0
    w.person.wrong_rate = 0.0
    w.person.talk_rate = 0.0
    w.person.pending = None
    if hasattr(w.person, "away"):
        w.person.away = 0
    w.ask_text = "사전이?"
    w.step("ask", query="사전이")
    ans = getattr(w, "last_answer", None) or {}
    scr = w.screen
    return [check(f"세상에서 묻기: 대답 '{ans.get('text')}'(알아들음 {ans.get('understood')}), 눌러 볼 수 있는 말 "
                  f"{sorted(getattr(scr, 'links', []))}",
                  str(ans.get("text", "")).startswith("사전? ") and ans.get("understood") is True
                  and "사전" in getattr(scr, "links", set()))]


def main():
    results = part_person() + part_world()
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
