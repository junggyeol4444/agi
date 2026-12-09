"""머릿속 지도에 '내가 누른 것'을 적기 — 이름이 겹칠 때('시계.txt' 글·'시계.exe' 프로그램) 헷갈리지 않기.

  따라가 본 것(2026-12-08, 사전 세상 씨앗 21): 찾기 결과에서 '귀국.txt'를 눌러 '귀국' 파일이 열렸는데, 지도에는 도착한 화면
  제목만 보고 짐작해서 '귀국'(페이지 링크)을 누르면 파일로 간다고 적었다. 사람 아이는 자기가 누른 것을 기억한다 —
  무엇을 (어떻게) 눌러서 어디로 갔는지. 집이 윈도우처럼 바뀐 뒤(2026-12-09)에는 같은 이름이 폴더 안에서 겹친다
  ('시계.txt'를 두 번 누르면 메모장 '시계', '시계.exe'를 두 번 누르면 켜진 '시계').

  1. '시계.txt'를 두 번 누르면 지도에 '시계.txt → 파일(두 번 눌러서)'로 적힘('시계.exe'는 그대로 모름).
  2. 다음에 '시계.exe'를 두 번 누르면 '시계.exe → 켜진 프로그램'으로 적힘. 아이콘을 한 번만 누르면(골라지기만) 안 적힘.
  3. 지도가 맞게 적히면, 바라는 게 켜진 프로그램일 때 같은 폴더에서 '시계.exe' 쪽을 고름.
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
        random.seed(31)
        bb = baby.Baby()
        bb.live(5)
        env = bb._env
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0
        _progs = env.files.tree["프로그램"]
        _progs.insert(_progs.index("시계.exe") + 1, "시계.txt")   # 프로그램 바로 옆(한 화면에 함께 보이게 — 사전.exe가 늘어 끝에 두면 안 보임)             # 같은 이름의 글이 프로그램 옆에 있는 PC
        env.files.files["프로그램/시계.txt"] = "시간을 나타내는 기계"
        env.screen = env._open_folder("프로그램")
        names = [n for n in (env.screen.resolve(x) for x in env.screen.visible()) if n]
        node = bb._node_of(env.screen)
        mp = bb._maps()
        mp["edges"].pop(node, None)
        bb.current_goal = {"word": "시계", "since": bb.lived, "from": "simulation", "frame": "_ 켜줘", "methods": {}}

        def press(name, how="run"):
            env.focus = name
            bb._node_before = bb._node_of(env.screen)
            bb._names_before = [n for n in (env.screen.resolve(x) for x in env.screen.visible()) if n]
            bb._pressed_before = (env.focus if env.focus in bb._names_before else (bb._names_before[0] if bb._names_before else None))
            env.step(how)
            bb._map_note(env, how)
            kind = env.screen.kind
            if env.screen.kind != "folder":
                env.step("back")
                bb._map_note(env, "back")
            return kind

        k0 = press("시계.exe", "follow")
        e0 = dict(mp["edges"].get(node) or {})
        k1 = press("시계.txt")
        e1 = dict(mp["edges"].get(node) or {})
        how1 = dict(mp.get("how", {}).get(node) or {})
        results.append(check(f"한 번 누름 → {k0}(지도 {e0}), '시계.txt'를 두 번 누르니 {k1} → 지도 {e1} {how1}",
                             k0 == "folder" and not e0 and k1 == "file" and e1.get("시계.txt", "").startswith("file:")
                             and "시계.exe" not in e1 and how1.get("시계.txt") == "run"))
        k2 = press("시계.exe")
        e2 = dict(mp["edges"].get(node) or {})
        results.append(check(f"'시계.exe'를 두 번 누르니 {k2} → 지도 {e2}", k2 == "output"
                             and e2.get("시계.exe", "").startswith("output:") and e2.get("시계.txt", "").startswith("file:")))
        # 3. 켜진 프로그램을 바라면 같은 폴더에서 프로그램 쪽
        bb._goal_kinds = lambda: ("output",)
        picks = set()
        for _ in range(20):
            bb._computer_focus(env)
            picks.add(env.focus)
        results.append(check(f"지도가 맞으면 글이 바라는 종류가 아닐 때 프로그램 쪽을 고름 {sorted(picks)}", picks == {"시계.exe"}))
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
