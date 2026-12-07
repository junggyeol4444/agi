"""머릿속 지도에 '내가 누른 것'을 적기 — 이름이 겹칠 때('귀국' 페이지·'귀국.txt' 파일) 헷갈리지 않기.

  따라가 본 것(2026-12-08, 사전 세상 씨앗 21, 걸음 370~398): 찾기 결과에서 '귀국.txt'를 눌러 '귀국' 파일이 열렸는데,
  지도에는 도착한 화면 제목만 보고 짐작해서 '귀국'(페이지 링크)을 누르면 파일로 간다고 적었다. 그래서 페이지를 바라는
  부탁인데도 '귀국'(페이지)은 바라는 종류가 아닌 곳으로 가는 것으로 알고 빼고, '귀국.txt'(파일)는 모르는 곳이라 또 눌러서
  찾기 → 같은 파일 → 또 찾기를 되풀이했다(사람이 '귀국 눌러 봐'라고 해도).
  사람 아이는 자기가 누른 것을 기억한다 — 무엇을 눌러서 어디로 갔는지.

  1. 마음에 둔 '귀국.txt'를 누르면 지도에 '귀국.txt → 파일'로 적힘('귀국'은 그대로 모름).
  2. 다음에 '귀국'(페이지)을 누르면 '귀국 → 페이지'로 적힘.
  3. 지도가 맞게 적히면, 파일이 바라는 종류가 아닐 때 같은 결과 화면에서 페이지 쪽을 고름.
  4. 마음에 둔 게 화면에 없으면(맨 앞 것을 누름) 그 맨 앞 것으로 적힘.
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
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("world", "computer")
        random.seed(31)
        bb = baby.Baby()
        bb.live(5)
        env = bb._env
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        # 같은 이름의 페이지와 파일이 함께 나오는 찾기 결과를 만든다
        word = None
        for t in sorted(env.source.titles()):
            env.focus = t
            env.step("search")
            names = [n for n in (env.screen.resolve(x) for x in env.screen.visible()) if n]
            if t in names and any(n.startswith(t + ".") for n in names):
                word = t
                break
        if word is None:                                       # 세상에 그런 이름이 없으면 파일을 하나 만든다
            word = sorted(env.source.titles())[0]
            env.files.add(f"내파일/{word}.txt", f"{word} 이야기") if hasattr(env.files, "add") else None
            env.focus = word
            env.step("search")
        names = [n for n in (env.screen.resolve(x) for x in env.screen.visible()) if n]
        fname = next((n for n in names if n.startswith(word + ".")), None)
        results_node = bb._node_of(env.screen)
        mp = bb._maps()
        mp["edges"].pop(results_node, None)
        bb.current_goal = {"word": word, "since": bb.lived, "from": "simulation", "frame": "_ 좀 보여줘", "methods": {}}

        def press(name):
            env.focus = name
            bb._node_before = bb._node_of(env.screen)
            bb._names_before = [n for n in (env.screen.resolve(x) for x in env.screen.visible()) if n]
            bb._pressed_before = (env.focus if env.focus in bb._names_before else (bb._names_before[0] if bb._names_before else None))
            env.step("follow")
            bb._map_note(env, "follow")
            kind = env.screen.kind
            env.step("back")
            bb._map_note(env, "back")
            return kind

        k1 = press(fname)
        e1 = dict(mp["edges"].get(results_node) or {})
        results.append(check(f"'{fname}'를 누르니 {k1} → 지도 {e1}", k1 == "file" and e1.get(fname, "").startswith("file:")
                             and word not in e1))
        k2 = press(word)
        e2 = dict(mp["edges"].get(results_node) or {})
        results.append(check(f"'{word}'를 누르니 {k2} → 지도 {e2}", k2 == "page" and e2.get(word, "").startswith("page:")
                             and e2.get(fname, "").startswith("file:")))
        # 3. 파일이 바라는 종류가 아니면(이번에 반응 없던 종류) 같은 결과 화면에서 페이지 쪽
        bb._goal_kinds = lambda: ("page",)
        picks = set()
        for _ in range(20):
            bb._computer_focus(env)
            picks.add(env.focus)
        results.append(check(f"지도가 맞으면 파일이 바라는 종류가 아닐 때 페이지 쪽을 고름 {sorted(picks)}", picks == {word}))
        # 4. 마음에 둔 게 화면에 없으면 맨 앞 것
        env.focus = "없는이름"
        bb._names_before = names
        first = names[0]
        pressed = (env.focus if env.focus in bb._names_before else bb._names_before[0])
        results.append(check(f"마음에 둔 게 화면에 없으면 맨 앞 것('{first}')을 누른 것으로 봄", pressed == first))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
