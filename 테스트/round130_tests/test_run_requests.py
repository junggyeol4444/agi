"""프로그램 실행 부탁 해내기 — 막히던 곳을 고친 것 시험(시뮬 세상, 임시 기억, 인터넷 없음).

  2. 그 말로 시작하는 게 하나뿐('시계.exe' — 바탕화면의 프로그램 바로가기)이면 그걸 마음에 둔다.
  3. 찾기 결과 화면 제목이 찾는 말이어도 '이미 열었다'로 착각하지 않고 손을 뻗는다.
  4. 말 속에 내가 아는 '것'의 이름이 있으면 그게 말하려는 것이다('나무에 대해 말해줘' → '나무', '대해'가 아님).
  (물어봐도 소용없으면 더 묻지 않고 직접 찾기, 실행 결과를 보여 줘야 하는 부탁이면 연 프로그램을 실행하기 — 정해 둔 차례라
   2026-12-08에 뺌. 아기처럼_바꾸기_목록.txt 다)
"""
import pathlib
import random
import tempfile

import baby


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(29)
        b = baby.Baby()
        b.live(3)
        env = b._active_world()
        env.person.talk_rate = 0.0
        env.person.pending = None
        m, fl = b._language()
        fl.learn_target("_ 실행해줘", "output")
        b.current_goal = {"word": "시계", "since": b.lived, "from": "simulation", "frame": "_ 실행해줘"}
        env.screen = env._home()                       # 바탕화면: 프로그램 바로가기 '시계.exe'(집이 윈도우처럼, 2026-12-09)
        b._computer_focus(env)
        results.append(check("그 말로 시작하는 게 하나뿐이면 그걸 마음에 둠", env.focus == "시계.exe"))
        w = sorted(env.source.titles())[0]           # 사전에 있는 말
        b.current_goal = {"word": w, "since": b.lived, "from": "simulation", "frame": "_ 찾아줘"}
        env.screen = env._dict_home()            # 집 사전 첫 화면(집엔 인터넷이 없음 — 2026-12-09)
        env.step("search", query=w)                   # 브라우저에서 웹 검색 → 결과 화면 제목도 그 말
        b._computer_focus(env)
        results.append(check(f"찾기 결과 제목이 찾는 말('{w}')이어도 손을 뻗음", env.screen.kind == "results"
                             and env.screen.title == w and b._sees_what_it_seeks(env)))

    import language_learning as ll
    fl2 = ll.FrameLearner(random.Random(2))
    segs = ["나무", "~에", "대해", "말해줘"]
    results.append(check("아는 '것'의 이름을 말하려는 것으로 봄", fl2.content_word(segs, {"나무", "대해"}, {"나무", "사과"}) == "나무"
                         and fl2.content_word(segs, {"대해"}, None) == "대해"))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
