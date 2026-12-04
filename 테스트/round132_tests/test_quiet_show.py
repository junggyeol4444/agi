"""찾으러 가서 못 끝냄(길 찾기) 시험 — 보여 줬는데 반응이 없으면 다른 걸 보여 주고, 가 본 곳은 기억해서 같은 데를 맴돌지 않는다.

  근거: 아기는 보여 준 게 통하지 않으면 다른 걸 보이거나 바꿔서 다시 알린다(Golinkoff 1986, Liszkowski 외 2008).
  사람이 반응하는 때를 겪어서 안다(Bigelow·Rochat 2006). 가 본 곳의 머릿속 지도로 길을 찾는다(Tolman 1948).
  전에는(4판 따라가 보기) '페이지 열어줘'에 같은 이름의 파일을 열어 놓고 29걸음 기다리기만 하고, '기타' 페이지를 찾다가
  같은 이름의 폴더로 다섯 번 되돌아가고, 찾기 결과 화면에서 누르지 않고 다시 찾기만 스물다섯 번 하고, 처음 화면에서 본 적 있는
  말을 찾으러 처음 화면을 끝까지 봤다가 딴 데 갔다가 또 돌아오기를 되풀이했다.

  1. 반응을 겪기 전엔 넉넉히(10걸음) 기다린 뒤 그 화면 종류를 이번 일에서 뺌, 사람이 반응한 걸 겪으면 그 사람 빠르기대로
     (가장 늦었던 것의 두 배 + 1, 적어도 2걸음).
  2. 사람이 자리에 없거나 무슨 말을 하면 '반응 없음'으로 안 셈. 새 일이면 다시 처음부터. 나갔다가 다시 같은 종류를
     보여 줘도 조용했던 걸음을 이어서 셈.
  3. 눌러 보니 같은 이름의 폴더였던 이름은 찾는 것으로 안 봄(눈앞에 보여도 안 누르고, 지도로도 거기로 안 감). 같은 이름이
     여럿 보이면 눌러 보니 바라는 종류로 가던 것을 먼저 마음에 둠. 실행 결과를 바라는 줄 알 때 프로그램 파일을 열어 둔 건
     거쳐 가는 중이라 '보여 줬는데 반응 없음'으로 안 셈. 보여 주는 중에 그 사람이 다른 걸 해 보라고 하면(도움말) 그 화면은
     바로 뺌. 눌러 봐서 아는 이름만 고르지 않고 아직 안 눌러 본 이름도 해 봄(바라는 종류가 아니던 것만 뺌).
  4. 이번 일에서 끝까지 봤는데 없던 곳은 다시 가지 않음(새 일이면 다시 감).
  5. 계획의 첫걸음이 이미 와 있는 자리로 오는 걸음이면 안다(그다음 걸음부터 함).
"""
import pathlib
import random
import tempfile


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    import baby
    import computer_world as cw
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("world", "computer")
        random.seed(71)
        bb = baby.Baby()
        bb.live(30)
        env = bb._env
        m, fl = bb._language()
        fr = "_ 페이지 열어줘"
        bb._people_row("simulation").pop("react", None)

        def start(word, frame=fr, src="simulation"):
            bb.current_goal = {"word": word, "since": bb.lived, "from": src, "frame": frame}
            bb.pending_utterance = {"frame": frame, "word": word, "option": "find", "tick": bb.lived,
                                    "text": f"{word} 페이지 열어줘", "source": src}

        def show(kind, title):
            env.screen = cw.Screen(kind, title, ["뜻", "풀이"], source=f"{kind}:{title}")

        def quiet_steps(n, ev=None):
            outs = []
            for _ in range(n):
                bb.lived += 1
                bb._quiet_check(env, ev, bb.lived)
                outs.append(list((bb.current_goal.get("quiet") or {}).get("out") or []))
            return outs

        # 1. 처음엔 넉넉히, 겪은 뒤엔 그 사람 빠르기대로
        bb._mind()["present"] = True
        start("볼거리")
        kinds0 = bb._goal_kinds()
        show("file", "볼거리")
        outs = quiet_steps(11)
        kinds1 = bb._goal_kinds()
        first = next((i for i, o in enumerate(outs) if o), None)
        results.append(check(f"반응을 겪기 전: 10걸음 기다린 뒤 파일 화면을 뺌(뺀 걸음 {first}), 보여 줄 종류 {kinds0} → {kinds1}",
                             first == 10 and "file" in kinds0 and "file" not in kinds1 and "page" in kinds1))
        # 사람이 반응한 걸 겪음: 보여 주고 3걸음 뒤 좋아함
        start("상류")
        show("page", "상류")
        quiet_steps(4)                    # 처음 걸음에 보여 주기 시작, 3걸음 더 조용
        bb._hear_tone("고마워", True)
        react = list(bb._people_row("simulation").get("react") or [])
        wait = bb._quiet_wait("simulation")
        results.append(check(f"맞는 걸 보여 주고 좋아하기까지 걸린 걸음을 적음 {react}, 이제 기다리는 걸음 {wait}(=3×2+1)",
                             react == [3] and wait == 7))
        bb._people_row("simulation")["react"] = [0, 1, 0]
        start("고전")
        show("page", "고전")
        outs = quiet_steps(4)
        first = next((i for i, o in enumerate(outs) if o), None)
        results.append(check(f"바로 반응하는 사람(0·1·0걸음): 조용한 지 {first}걸음에 다른 걸 봄(기다림 {bb._quiet_wait('simulation')})",
                             first == 3 and bb._quiet_wait("simulation") == 3))
        # 나갔다가 다시 같은 걸 보여 줘도 조용했던 걸음을 이어서 셈
        start("고래")                                       # 이 말투엔 페이지를 보여 줘야 한다는 걸 앎(위에서 배움)
        show("page", "고래")
        quiet_steps(2)                                     # 보여 주기 시작 + 1걸음 조용
        env.screen = cw.Screen("results", "고래", ["고래", "고래.txt"], links={"고래", "고래.txt"})
        quiet_steps(1)                                     # 나감
        show("page", "고래")
        back_ = quiet_steps(3)                             # 다시 보여 줌(시작) + 2걸음 조용 → 합 3걸음
        results.append(check(f"나갔다가 다시 같은 걸 보여 줘도 이어서 셈: {back_[-1]} (조용했던 걸음 합 "
                             f"{(bb.current_goal.get('quiet') or {}).get('steps')})",
                             back_[-1] == ["page"] and back_[-2] == []))

        # 2. 자리에 없음 · 사람이 말함 · 새 일
        start("기와")
        show("page", "기와")
        bb._mind()["present"] = False
        away = quiet_steps(8)
        bb._mind()["present"] = True
        talk = quiet_steps(8, ev={"type": "utter", "text": "기와 눌러 봐"})
        start("나무")
        show("page", "나무")
        fresh = (bb.current_goal.get("quiet") or {}).get("out")
        results.append(check(f"자리에 없을 때 {away[-1]}·사람이 말할 때 {talk[-1]}는 안 셈, 새 일은 처음부터 {fresh}",
                             away[-1] == [] and talk[-1] == [] and not fresh))
        # 배운 종류(페이지)를 보여 줬는데 조용하면 그것도 이번엔 빼고 다른 걸 해 봄
        fr2 = "_ 좀 보여줘"
        fl.learn_target(fr2, "page")
        start("보리", frame=fr2)
        before = bb._goal_kinds()
        show("page", "보리")
        quiet_steps(4)
        after = bb._goal_kinds()
        results.append(check(f"배운 종류도 이번에 반응이 없으면 빼고 다른 것 {before} → {after}",
                             before == ("page",) and "page" not in after and after))

        # 실행 결과를 바라는 줄 알 때 프로그램 파일을 열어 둔 건 거쳐 가는 중(보여 준 걸로 안 셈)
        fr3 = "_ 켜줘"
        fl.learn_target(fr3, "output")
        start("주사위", frame=fr3)
        show("file", "주사위")
        passing = quiet_steps(8)
        results.append(check(f"실행 부탁: 프로그램 파일을 열어 둔 채 조용해도 빼지 않음 {passing[-1]}", passing[-1] == []))

        # 눌러 보니 어디로 갔는지 아는 것: 바라는 종류로 가던 이름을 먼저 마음에 둠
        mp = bb._maps()
        mp["edges"]["results:볼거리"] = {"볼거리": "page:볼거리", "볼거리.txt": "file:볼거리"}
        env.screen = cw.Screen("results", "볼거리", ["볼거리", "볼거리.txt"], links={"볼거리", "볼거리.txt"})
        start("볼거리", frame=fr2)                     # 페이지를 바람(배운 것)
        bb._computer_focus(env)
        f_page = env.focus
        fr4 = "_ 파일 열어줘"
        fl.learn_target(fr4, "file")
        start("볼거리", frame=fr4)                     # 파일을 바람
        bb._computer_focus(env)
        f_file = env.focus
        results.append(check(f"페이지를 바라면 '{f_page}', 파일을 바라면 '{f_file}'를 마음에 둠(눌러 보니 어디로 갔는지 앎)",
                             f_page == "볼거리" and f_file == "볼거리.txt"))

        # 보여 주는 중에 그 사람이 다른 걸 해 보라고 함(도움말) → 그 화면은 바로 뺌
        fr5 = "_ 실행해줘"
        start("시계", frame=fr5)
        show("page", "시계")
        bb.lived += 1
        bb._step = {"word": "시계", "frame": fr5, "action": "search", "tick": bb.lived, "did": None,
                    "text": "시계 찾아봐", "goal": "시계", "heard": "시계"}
        bb._quiet_check(env, {"type": "utter", "text": "시계 찾아봐"}, bb.lived)
        red = list((bb.current_goal.get("quiet") or {}).get("out") or [])
        results.append(check(f"보여 주는 중에 다른 걸 해 보라고 하면 그 화면은 바로 뺌 {red}, 성장 보기 "
                             f"{bb._step_view().get('보여 주는데 다른 걸 해 보라고 해서 그 화면은 뺌')}",
                             red == ["page"] and bb._step_view().get("보여 주는데 다른 걸 해 보라고 해서 그 화면은 뺌") == 1))
        # 아직 안 눌러 본 이름은 해 볼 만함(눌러 봐서 아는 것만 고르지 않음)
        mp = bb._maps()
        mp["edges"]["results:시계"] = {"시계": "page:시계"}
        env.screen = cw.Screen("results", "시계", ["시계", "시계.exe"], links={"시계", "시계.exe"})
        start("시계", frame="_ 켜 ~줘")                     # 처음 듣는 말투(무엇을 보여 줘야 할지 모름)
        seen = set()
        for _ in range(40):
            bb._computer_focus(env)
            seen.add(env.focus)
        results.append(check(f"아직 안 눌러 본 이름도 해 봄(처음 듣는 말투): {sorted(seen)}", seen == {"시계", "시계.exe"}))

        # 3. 같은 이름의 폴더
        start("기타", frame=fr2)
        mp = bb._maps()
        mp["seen"]["folder:내파일"] = {"기타": [5, -1], "경제": [5, -1]}
        mp["visits"]["folder:내파일"] = 5
        mp["edges"].setdefault("home:", {})["내파일"] = "folder:내파일"
        mp["seen"].setdefault("home:", {})["내파일"] = [9, 10 ** 6]       # 이번에 처음 화면에서 '내파일'을 봄
        mp["visits"]["home:"] = max(9, mp["visits"].get("home:", 0))
        bb._map_visit = ("home:", 10 ** 6)
        mp["edges"]["folder:내파일"] = {"기타": "folder:기타"}
        env.screen = cw.Screen("folder", "내파일", ["기타", "경제"], links={"기타", "경제"}, source="files:")
        env.focus = "기타"
        sees = bb._sees_what_it_seeks(env)
        env.screen = cw.Screen("home", None, ["내파일"], links={"내파일"})
        route = bb._map_route(env, "기타")
        orig = bb._leads_elsewhere
        bb._leads_elsewhere = lambda node, name: False          # 전 방식(이름만 보고 감)
        env.screen = cw.Screen("folder", "내파일", ["기타", "경제"], links={"기타", "경제"}, source="files:")
        old_sees = bb._sees_what_it_seeks(env)
        env.screen = cw.Screen("home", None, ["내파일"], links={"내파일"})
        old_route = bb._map_route(env, "기타")
        bb._leads_elsewhere = orig
        mp["edges"]["folder:프로그램"] = {"주사위.exe": "file:주사위"}
        stepping = bb._leads_elsewhere("folder:프로그램", "주사위.exe")
        results.append(check(f"눌러 보니 폴더였던 '기타': 눈앞에 보여도 안 누름({sees}, 전 방식 {old_sees}), "
                             f"지도로도 안 감({route}, 전 방식 {old_route}), 파일로 가던 이름은 막지 않음({stepping})",
                             sees is False and old_sees is True and route is None and old_route == "follow"
                             and stepping is False))

        # 4. 이번 일에서 끝까지 봤는데 없던 곳
        start("곧잘", frame=fr2)
        mp["seen"]["home:"]["곧잘"] = [1, -1]
        bb._map_visit = ("home:", 10 ** 6)
        env.screen = cw.Screen("home", None, ["내파일"], links={"내파일"})      # 끝까지 봤는데 없음
        r1 = bb._map_route(env, "곧잘")
        looked = list(bb.current_goal.get("looked") or [])
        env.screen = cw.Screen("page", "모기", ["뜻"], source="page:모기")
        r2 = bb._map_route(env, "곧잘")
        start("곧잘", frame=fr2)                                 # 새 일
        r3 = bb._map_route(env, "곧잘")
        results.append(check(f"처음 화면을 끝까지 봤는데 없음 → 봤던 곳 {looked}, 딴 데서 다시 거기로 안 감({r2}), "
                             f"새 일이면 다시 가 봄({r3})", r1 is None and looked == ["home:"] and r2 is None and r3 == "home"))

        # 5. 이미 와 있는 자리
        bb.last_signal = ("chg:same", "link:yes", "match:yes", "scr:results", "who:quiet")
        here = {"action": "search", "after": ["chg:new", "link:yes", "match:yes", "scr:results", "who:quiet"]}
        there = {"action": "follow", "after": ["chg:new", "link:yes", "match:yes", "scr:page", "who:quiet"]}
        results.append(check(f"계획의 첫걸음(다시 찾기)이 지금 모습 그대로면 이미 와 있음 {bb._no_progress(here)}, "
                             f"페이지로 가는 걸음은 아님 {bb._no_progress(there)}",
                             bb._no_progress(here) is True and bb._no_progress(there) is False))

        view = bb._step_view().get("보여 줬는데 반응이 없어 다른 걸 보여 줌")
        pv = bb._people_view()["사람"].get("simulation") or {}
        results.append(check(f"성장 보기: 반응 없어 다른 걸 보여 준 수 {view}, 사람 보기 {pv.get('맞는 걸 보여 주면 반응까지 걸린 걸음(최근)')}·"
                             f"{pv.get('이만큼 조용하면 아닌 걸로 봄')}", view and view >= 3 and pv.get("이만큼 조용하면 아닌 걸로 봄") == 3))

        bb.save()
        bb._close_long_memory()
        bb2 = baby.Baby()
        bb2.load_recovering()
        results.append(check(f"저장했다 다시 켜도 그 사람 빠르기 그대로 {bb2._people_row('simulation').get('react')}",
                             bb2._people_row("simulation").get("react") == [0, 1, 0]))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
