"""Round 145: 되묻기 고침(진행기록 128) — 가짜 부모가 '뭐라고?'를 되풀이하지 않고, 아기가 방금 한 말을 되물으면 다시
말해 주고, 아기가 말을 해도 부탁 기다림이 끝나면 부탁을 그만두는지.

  1. 아기가 사람이 방금 한 말의 일부를 되물음('처음?' ← '처음 화면으로 가 봐'): '응, ' 붙여 다시 해 줌 — 또 되물으면
     기다림('뭐라고?' 아님)
  2. 아기의 열린 되묻기('뭐라고?'): 방금 한 말을 다시 해 줌 — 또 '뭐라고?'면 기다림
  3. 못 알아들을 말: '뭐라고?' 한 번 — 또 그 말이거나 아기가 '뭐라고?'로 따라 해도 기다림, 방금(3걸음)이 지나면 다시 물음
  4. 부탁을 기다리는 중 아기가 걸음마다 말해도 기다림 끝(PATIENCE)이 지나면 부탁을 그만둠(해 보이거나 끝냄)
  5. 1500걸음 살며 사람이 두 걸음 잇달아 '뭐라고?' 한 적 없음(씨앗 21에선 1677번 잇달았다), 부탁이 이어짐
"""
import computer_world as cw

ok_all = []


def check(name, cond):
    print(("통과 " if cond else "실패 ") + name, flush=True)
    return bool(cond)


ENTRIES = [{"word": "사과", "definition": "사과나무의 열매.", "category": "과일"},
           {"word": "배", "definition": "배나무의 열매.", "category": "과일"},
           {"word": "바다", "definition": "짠물이 넓게 있는 곳.", "category": "자연"}]


def person():
    env = cw.ComputerWorld(cw.SimSource(ENTRIES), seed=1, files=cw.SimFiles(ENTRIES))
    p = env.person
    p.AWAY_RATE = 0                      # 시험 중 자리 비움 없음
    p.talk_rate = max(p.talk_rate, 0.5)
    p._calls = getattr(p, "_calls", 0)
    return env, p


def scr():
    return cw.Screen("dict", "사과", ["사과", "사과나무의", "열매.", "배"], ("배",))


def say(p, text):
    p.hear(text)
    ev = p.maybe_talk(scr())
    return (ev or {}).get("text")


def part_partial_repeat():
    _, p = person()
    p._last_said = {"text": "처음 화면으로 가 봐", "at": p._calls, "kind": "say"}
    a = say(p, "처음?")
    b = say(p, "처음?")
    return [check(f"'처음?' ← '처음 화면으로 가 봐': 다시 말해 줌('{a}'), 또 되물으면 기다림({b!r})",
                  a == "응, 처음 화면으로 가 봐" and b is None)]


def part_open_repair():
    _, p = person()
    p._last_said = {"text": "이건 사과야", "at": p._calls, "kind": "say"}
    a = say(p, "뭐라고?")
    b = say(p, "뭐라고?")
    return [check(f"아기 '뭐라고?': 방금 한 말을 다시('{a}'), 또 '뭐라고?'면 기다림({b!r})", a == "이건 사과야" and b is None)]


def part_repair_once():
    _, p = person()
    p._last_said = None
    a = say(p, "아바바")
    b = say(p, "아바바")
    c = say(p, "뭐라고?")
    p._calls += p.SAID_MEMORY + 1         # 방금(3걸음)이 지남
    d = say(p, "아바바")
    return [check(f"못 알아들을 말: '{a}' 한 번, 또 그 말 {b!r}, 아기가 '뭐라고?' {c!r}, 3걸음 지나 다시 '{d}'",
                  a == p.REPAIR and b is None and c is None and d == p.REPAIR)]


def part_request_ends():
    env, p = person()
    s = scr()
    p.ask_level = 1
    pd, ev = p._visible_request(s)
    p.pending = pd
    ended_at = None
    for i in range(p.PATIENCE + 5):
        p.hear("아바바")
        p.maybe_talk(s)
        if p.pending is not pd or pd.get("demo"):
            ended_at = i + 1
            break
    return [check(f"부탁('{(ev or {}).get('text')}', {pd.get('intent')}) 중 아기가 걸음마다 말해도 {ended_at}걸음에 그만둠"
                  f"(기다림 끝 {p.PATIENCE})", pd.get("intent") in cw.SATISFIED_BY and ended_at is not None
                  and ended_at <= p.PATIENCE + 1)]


def part_live():
    import baby
    b = baby.reset_baby()
    p = b._active_world().person
    said = []
    orig = p.maybe_talk

    def spy(screen):
        before = p.pending
        ev = orig(screen)
        pd = p.pending
        new_req = pd is not None and pd is not before and pd.get("level") and pd.get("age") == 0 and not pd.get("demo")
        said.append(((ev or {}).get("text"), bool(new_req and ev)))
        return ev

    p.maybe_talk = spy
    b.live(1500)
    rep = [t == p.REPAIR for t, _ in said]
    twice = sum(1 for a, c in zip(rep, rep[1:]) if a and c)
    half = len(said) // 2
    reqs = (sum(r for _, r in said[:half]), sum(r for _, r in said[half:]))
    return [check(f"1500걸음: '뭐라고?' {sum(rep)}번, 두 걸음 잇달아 {twice}번, 부탁 앞·뒤 절반 {reqs}",
                  twice == 0 and sum(reqs) > 0)]


def main():
    results = part_partial_repeat() + part_open_repair() + part_repair_once() + part_request_ends() + part_live()
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
