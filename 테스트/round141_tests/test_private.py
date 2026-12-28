"""혼잣말 시험 — 다시 짜기 ⑥(2026-12-14). 재설계안 3-1 아기 4: 혼잣말은 규칙으로 넣지 않고 길만 열어 둔다 — 사람이
도와주며 한 말("그거 눌러 봐")을 아기가 혼자 할 때 자기한테 하게 되는 길. 처음엔 소리 내서(채팅·기록에 보임), 나중엔 속으로.

  1. 일을 하다 사람이 도와주며 한 말을 몸으로 따라 했으면 들은 자리(화면)와 같이 남음. 말로 대답한 건 안 남음.
     그 일이 됐는지도 적힘.
  2. 같은 종류의 일을 하다 같은 종류의 화면(바탕화면·폴더·찾은 목록 …)에서 막히면(그 일을 시작하고 PRIVATE_AFTER걸음
     넘게 길이 안 떠오름) 그때 됐던 말을
     나한테 함: 가는 길에 누른 이름이면 그대로("내파일 열어 봐"), 하던 일의 낱말이었으면 지금 일의 낱말로("동물 찾아봐").
     그 말투에 통한 몸 동작을 함. 사람에게 가지 않고 채팅엔 '혼잣말'로 보임.
  3. 안 하는 때: 들은 적 없음 · 그 말을 듣고도 일이 안 됐음 · 다른 종류의 화면 · 가는 길 이름이 지금 안 보임 · 막 시작한 일 ·
     같은 화면에서 같은 일로 또 · '그냥'을 고름(그것도 겪은 것으로 남음). 제목이 다른 같은 종류의 화면에선 함.
  4. 그 일을 해냈나로 배움: 혼잣말할지·그 말투에 한 몸 동작. 같은 말투의 혼잣말로 INNER_AFTER번 해내면 속으로(채팅엔 안 보임).
     끝(~야 등)은 붙여 말함.
  5. 사이트: 혼잣말은 '아기(혼잣말)'로 보이고 👍👎·읽어 주기는 없음.
"""
import pathlib

import language_learning as ll


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    import baby
    import computer_world as cw
    out = []
    b = baby.reset_baby()
    env = b._active_world()                      # 바탕화면: 내파일·사전·메모장·시계
    home = env.screen
    f = b._language()[1]
    real_choose = f.choose
    pick = {"private": ll.SAY_HEARD, "hear": None}

    def choose(frame, allowed=ll.OPTIONS, **kw):
        if frame == b.PRIVATE:
            return pick["private"]
        if pick["hear"] is not None:
            return pick["hear"]
        return real_choose(frame, allowed, **kw)

    def mine():
        return [e for e in (b.said_log or []) if e.get("self")]

    def goal(word, ago=20, src="simulation"):
        g = {"word": word, "since": b.lived - ago, "from": src, "methods": {}}
        b.current_goal = g
        return g

    f.choose = choose
    try:
        b.lived = 100
        st = b._private_state()
        # 1) 들은 자리와 같이 남음
        none_yet = b._private_guide(env, goal("과일", ago=50))
        g1 = goal("과일")
        pick["hear"] = "몸:실행"
        b._hear_utterance("내파일 열어 봐", "simulation", env)          # 몸으로 따라 함
        pick["hear"] = ll.SAY_ECHO
        b._hear_utterance("사전 열어 봐", "simulation", env)            # 말로만 따라 함: 안 남음
        pick["hear"] = None
        rows = st["heard"].get(b._node_of(home)) or []
        b._finish_goal(True, "보임")
        out.append(check(f"들은 자리와 같이 남음: 들은 적 없을 땐 혼잣말 없음({none_yet}), 남은 것 "
                         f"{[(r['frame'], r['slot'], r['ok']) for r in rows]}, 그 일 {g1.get('heard_ids')}",
                         none_yet is None and len(rows) == 1 and rows[0]["frame"] == "_ 열어 봐"
                         and rows[0]["slot"] == "내파일" and rows[0]["ok"] == 1 and g1.get("heard_ids") == [rows[0]["id"]]))
        # 2) 같은 자리에서 막힘 → 그때 됐던 말을 나한테(가는 길 이름 그대로)
        f.update("_ 열어 봐", "몸:실행", True, 101)
        f.update("_ 열어 봐", "몸:실행", True, 102)
        env.person._heard = None
        g2 = goal("동물")
        act = b._private_guide(env, g2)
        said = mine()
        log1 = [line for line in b.computer_log if "혼잣말" in line]
        out.append(check(f"같은 자리에서 막힘 → '{said[-1]['text'] if said else None}'(기록 {log1[-1:]}) → 몸 동작 {act}, "
                         f"눈길 {env.focus}, 사람에겐 안 감({env.person._heard})",
                         act == "run" and said and said[-1]["text"] == "내파일 열어 봐" and env.focus == "내파일"
                         and env.person._heard is None and log1))
        # 하던 일의 낱말이었던 말은 지금 일의 낱말로
        results = cw.Screen("results", "찾기", ["사과", "배"], {"사과", "배"})
        env.screen = results
        g3 = goal("과일")
        pick["hear"] = "몸:찾기 칸"
        b._hear_utterance("과일 찾아봐", "simulation", env)
        pick["hear"] = None
        b._finish_goal(True, "보임")
        f.update("_ 찾아봐", "몸:찾기 칸", True, 103)
        f.update("_ 찾아봐", "몸:찾기 칸", True, 104)
        b._private_last = None
        act3 = b._private_guide(env, goal("동물"))
        out.append(check(f"하던 일의 낱말이었던 말 → '{mine()[-1]['text']}', 몸 동작 {act3}, 눈길 {env.focus}",
                         act3 == "search" and mine()[-1]["text"] == "동물 찾아봐" and env.focus == "동물"))
        # 3) 안 하는 때
        b._private_last = None
        again_ok = b._private_guide(env, goal("나무"))                  # 같은 화면, 다른 일: 함
        again = b._private_guide(env, b.current_goal)                   # 같은 화면 같은 일 또: 안 함
        env.screen = cw.Screen("results", "다른 찾기", ["감", "귤"], {"감", "귤"})
        b._private_last = None
        alike = b._private_guide(env, goal("하늘"))                     # 제목이 다른 같은 종류의 화면: 함
        alike_text = mine()[-1]["text"]
        early = b._private_guide(env, goal("구름", ago=2))              # 막 시작함
        env.screen = cw.Screen("page", "글", ["글", "말"], set())
        b._private_last = None
        other = b._private_guide(env, goal("나무"))                     # 다른 종류의 화면(글)
        g4 = goal("기계")
        pick["hear"] = "몸:누르기"
        b._hear_utterance("말 눌러 봐", "simulation", env)              # 듣고 따라 했는데 그 일이 안 됨
        pick["hear"] = None
        b._finish_goal(False, "오래 못 찾음")
        f.update("_ 눌러 봐", "몸:누르기", True, 105)
        f.update("_ 눌러 봐", "몸:누르기", True, 106)
        b._private_last = None
        failed = b._private_guide(env, goal("사람"))
        env.screen = cw.Screen("home", None, ["사전.exe", "메모장.exe"], set())   # 바탕화면인데 내파일이 안 보임
        b._private_last = None
        hidden = b._private_guide(env, goal("사람"))
        env.screen = home
        b._private_last = None
        pick["private"] = ll.JUST
        g5 = goal("사람")
        quiet = b._private_guide(env, g5)
        pick["private"] = ll.SAY_HEARD
        out.append(check(f"같은 화면 다른 일 {again_ok} / 같은 일 또 {again}, 제목이 다른 같은 종류의 화면 {alike} "
                         f"'{alike_text}'", again_ok == "search" and again is None and alike == "search"
                         and alike_text == "하늘 찾아봐"))
        out.append(check(f"안 하는 때: 막 시작 {early}, 다른 종류의 화면 {other}, "
                         f"듣고도 안 된 말 {failed}, 가는 길 이름 안 보임 {hidden}, '그냥' {quiet}(남은 것 {g5.get('private')})",
                         early is None and other is None and failed is None
                         and hidden is None and quiet is None and g5.get("private") == [[b.PRIVATE, ll.JUST]]))
        # 4) 해냈나로 배움 → 여러 번 해내면 속으로
        before = f.evidence(b.PRIVATE, ll.SAY_HEARD)
        g6 = goal("사람")
        b._private_last = None
        b._private_guide(env, g6)
        ok_before = next(r["ok"] for r in st["heard"][b._node_of(home)])
        b.current_goal = g6
        b._finish_goal(True, "보임")
        after = f.evidence(b.PRIVATE, ll.SAY_HEARD)
        ok_after = next(r["ok"] for r in st["heard"][b._node_of(home)])
        done1 = st["done"].get("_ 열어 봐")
        for word in ("나무", "구름", "기계", "동물", "과일"):
            g = goal(word)
            b._private_last = None
            b._private_guide(env, g)
            b.current_goal = g
            b._finish_goal(True, "보임")
        n_said = len(mine())
        b._private_last = None
        act2 = b._private_guide(env, goal("사람"))
        n_said2 = len(mine())
        inner = [line for line in b.computer_log if "속으로" in line]
        # (몸 동작은 그 말투에 겪은 대로 뽑음 — 위 3)에서 '_ 눌러 봐'에 누르기가 통한 것이 비슷한 말투로 조금 건너와
        # '_ 열어 봐'에도 누르기가 뽑힐 수 있어 어느 몸 동작인지는 안 봄)
        ev_ = {o: f.evidence("_ 열어 봐", o) for o in ("몸:실행", "몸:누르기")}
        out.append(check(f"해냄으로 배움: 혼잣말 좋음 {before[0]}→{after[0]}, 그 말 됨 {ok_before}→{ok_after}, 그 말투로 해낸 수 "
                         f"{done1}, {b.INNER_AFTER}번 넘게 해낸 뒤엔 속으로({inner[-1:]}, 채팅 {n_said}→{n_said2}, 몸 동작 {act2}, "
                         f"'_ 열어 봐'에 겪은 것 {ev_})",
                         after[0] == before[0] + 1 and ok_after == ok_before + 1 and done1 == 1
                         and act2 in b.BODY_ACTIONS.values() and n_said2 == n_said and inner))
        # 끝(~야)을 붙여 말함
        env.screen = results
        st["heard"].setdefault(b._node_of(results), []).append(
            {"id": 999, "frame": "_ ~야", "slot": "goal", "kinds": b._kinds_for({}), "ok": 3, "fail": 0, "text": "과일이야"})
        for r in st["heard"][b._node_of(results)]:
            if r["frame"] != "_ ~야":
                r["ok"] = 0                                      # '~야'만 남게
        f.update("_ ~야", "몸:누르기", True, 200)
        f.update("_ ~야", "몸:누르기", True, 201)
        b._private_last = None
        b._private_guide(env, goal("배"))
        out.append(check(f"끝을 붙여 말함: '{mine()[-1].get('text')}'", mine()[-1].get("text") == "배야"))
    finally:
        f.choose = real_choose
    page = (pathlib.Path(__file__).resolve().parent / "index.html")
    html = page.read_text(encoding="utf-8") if page.exists() else ""
    out.append(check("사이트: 혼잣말은 '아기(혼잣말)'로, 👍👎·읽어 주기 없이",
                     "아기(혼잣말)" in html and "if(e.self)" in html))
    print(f"{sum(out)}/{len(out)} 통과")
    return 0 if all(out) else 1


if __name__ == "__main__":
    raise SystemExit(main())
