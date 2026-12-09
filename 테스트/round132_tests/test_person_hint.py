"""시뮬 사람이 알려 주는 길(귀띔) 시험 — 같은 이름의 글과 프로그램이 함께 있어도 부탁한 그것으로 가는 길을 알려 준다.

  사전 세상에는 '시계'라는 낱말이 있어 '시계.txt'(글)와 '시계.exe'(프로그램)가 같은 이름으로 함께 있다. 전에는 사람이
  이름 앞부분만 보고 길을 골라서 '시계 켜줘'에 '시계.txt 눌러 봐' 같은 틀린 길을 알려 줬다. 세상 쪽 고침 — 아기는 그대로.
  집이 윈도우처럼 바뀐 뒤(2026-12-09, 집_설계안.txt ①): 아이콘은 두 번 눌러야 열리고(run), 시작 검색은 이름이 딱 맞는
  프로그램을 먼저 켠다. 사람은 이걸 알고 길을 알려 준다.

  1. 실행 부탁: 바탕화면이면 '시계.exe'를 두 번 누르라고 함, 글(시계.txt)을 열어 놓았으면 찾으라고 함(시작 검색이
     프로그램을 켬), 브라우저에 있으면 바탕화면으로 가라고 함(브라우저의 찾기는 웹 검색).
  2. 파일 부탁: 시작 검색은 같은 이름의 프로그램을 켜므로 내파일 → 그 폴더 → '시계.txt'를 차례로 두 번 누르라고 함.
  3. '시계.exe 켜 봐'라고 했는데 '시계.txt'를 열었으면 한 걸로 안 침(제목은 둘 다 '시계').
  4. 이름이 겹치지 않는 것: 파일 부탁은 바로 찾으라고(시작 검색으로 열림), 페이지 부탁은 같은 이름의 내 파일이 있으면
     사전을 열라고(집엔 인터넷이 없음 — 2026-12-09), 사전 창에 그 낱말이 보이면 누르라고 함.
"""
import random


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    import computer_world as cw
    entries = [{"word": "시계", "definition": "시간을 나타내는 기계", "category": "생활"},
               {"word": "사과", "definition": "둥글고 빨간 과일", "category": "음식"}]
    src = cw.SimSource(entries)
    files = cw.SimFiles(entries)
    p = cw.SimPerson(src, random.Random(3))
    p.files = files
    world = cw.ComputerWorld(src, person=p, seed=3, files=files)
    desk = world._home()
    txt = next(path for path in files.files if path.endswith("시계.txt"))
    exe = "프로그램/시계.exe"
    txt_scr = world._open_file(txt)
    exe_scr = world._launch(exe)
    web = cw.Screen("results", "시계", ["시계"], ["시계"], source="search")
    run = {"intent": "run_request", "word": "시계", "age": 5}
    opn = {"intent": "file_request", "word": "시계", "age": 5}

    a = p._next_step(desk, run)
    c = p._next_step(txt_scr, run)
    d = p._next_step(web, run)
    results.append(check(f"실행 부탁: 바탕화면에서 {a[:2]}, 글을 열어 놓았으면 {c[:2]}, 브라우저에선 {d[:2]}",
                         a[:2] == ("run", "시계.exe") and c[:2] == ("search", "시계") and d[:2] == ("home", None)))
    root = world._open_folder("")
    life = world._open_folder("생활")
    e = [p._next_step(s, opn)[:2] for s in (desk, root, life, exe_scr)]
    results.append(check(f"파일 부탁: 바탕화면·내파일·생활 폴더·켜 놓은 시계에서 {e}",
                         e == [("run", "내파일"), ("run", "생활"), ("run", "시계.txt"), ("home", None)]))
    hint = {"action": "run", "name": "시계.exe", "kind": "output"}
    results.append(check(f"'시계.exe 켜 봐' 뒤에 글을 열면 한 걸로 안 침({p._did(txt_scr, hint)}), "
                         f"프로그램이 켜지면 한 것({p._did(exe_scr, hint)})",
                         p._did(txt_scr, hint) is False and p._did(exe_scr, hint) is True))
    # 이름이 겹치지 않는 것
    g = p._next_step(desk, {"intent": "file_request", "word": "사과", "age": 5})
    h = p._next_step(desk, {"intent": "request", "word": "사과", "age": 5})
    start = cw.Screen("dict", "사전", ["사과", "시계"], ["사과", "시계"], source="dict")    # 집 사전 첫 화면(2026-12-09)
    i = p._next_step(start, {"intent": "request", "word": "사과", "age": 5})
    results.append(check(f"겹치지 않는 이름: 파일 {g[:2]}, 페이지(바탕화면) {h[:2]}, 페이지(시작 페이지) {i[:2]}",
                         g[:2] == ("search", "사과") and h[:2] == ("run", cw.DICT_PROGRAM)
                         and i[:2] == ("follow", "사과")))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
