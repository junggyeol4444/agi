"""시뮬 사람이 알려 주는 길(귀띔) 시험 — 같은 이름의 글과 프로그램이 함께 있어도 부탁한 그것으로 가는 길을 알려 준다.

  사전 세상에는 '시계'라는 낱말이 있어 '시계.txt'(글)와 '시계.exe'(프로그램)가 같은 이름으로 함께 있다. 전에는 사람이
  이름 앞부분만 보고 길을 골라서 '시계 켜줘'에 '시계.txt 눌러 봐' → 그 글을 열면 '시계 실행해 봐'로 틀린 길을 알려 줬다
  (따라가 보니 프로그램 부탁 실패의 큰 몫). 세상 쪽 고침 — 아기는 그대로.

  1. 실행 부탁: 찾기 결과에 둘 다 보이면 '시계.exe'를 누르라고 함, 글(시계.txt)을 열어 놓았으면 실행하라고 하지 않고 다시
     찾으라고 함, 프로그램을 열어 놓았으면 실행하라고 함.
  2. 파일 부탁: '시계.txt'를 누르라고 함.
  3. '시계.exe를 눌러 봐'라고 했는데 '시계.txt'를 열었으면 한 걸로 안 침(제목은 둘 다 '시계').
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
    txt = next(path for path in files.files if path.endswith("시계.txt"))
    exe = "프로그램/시계.exe"
    results_scr = cw.Screen("results", "시계", ["시계.txt", "시계.exe", "시계"], ["시계.txt", "시계.exe", "시계"],
                            source="search", targets={"시계.txt": ("file", txt), "시계.exe": ("file", exe)})
    # 이름 순서가 바뀌어도 같은지(전에는 먼저 보이는 것을 골랐다)
    results_rev = cw.Screen("results", "시계", ["시계.exe", "시계.txt", "시계"], ["시계.txt", "시계.exe", "시계"],
                            source="search", targets={"시계.txt": ("file", txt), "시계.exe": ("file", exe)})
    txt_scr = cw.Screen("file", "시계", ["시간을", "나타내는", "기계"], (), source=f"file:{txt}",
                        targets={"__path__": ("file", txt)})
    exe_scr = cw.Screen("file", "시계", [], (), source=f"file:{exe}", targets={"__path__": ("file", exe)})
    run = {"intent": "run_request", "word": "시계", "age": 5}
    opn = {"intent": "file_request", "word": "시계", "age": 5}

    a = p._next_step(results_scr, run)
    b = p._next_step(results_rev, run)
    c = p._next_step(txt_scr, run)
    d = p._next_step(exe_scr, run)
    results.append(check(f"실행 부탁: 결과에서 {a[:2]}·{b[:2]}, 글을 열어 놓았으면 {c[:2]}, 프로그램을 열어 놓았으면 {d[:2]}",
                         a[:2] == ("follow", "시계.exe") and b[:2] == ("follow", "시계.exe")
                         and c[0] == "search" and d[:2] == ("run", "시계")))
    e = p._next_step(results_rev, opn)
    f = p._next_step(results_scr, opn)
    results.append(check(f"파일 부탁: 결과에서 {e[:2]}·{f[:2]}", e[:2] == ("follow", "시계.txt") and f[:2] == ("follow", "시계.txt")))
    hint = {"action": "follow", "name": "시계.exe", "kind": "file"}
    results.append(check(f"'시계.exe 눌러 봐' 뒤에 글을 열면 한 걸로 안 침({p._did(txt_scr, hint)}), "
                         f"프로그램을 열면 한 것({p._did(exe_scr, hint)})",
                         p._did(txt_scr, hint) is False and p._did(exe_scr, hint) is True))
    # 이름이 겹치지 않는 것은 전과 같음
    apple = cw.Screen("results", "사과", ["사과", "사과.txt"], ["사과", "사과.txt"], source="search",
                      targets={"사과.txt": ("file", next(x for x in files.files if x.endswith("사과.txt")))})
    g = p._next_step(apple, {"intent": "file_request", "word": "사과", "age": 5})
    h = p._next_step(apple, {"intent": "request", "word": "사과", "age": 5})
    results.append(check(f"겹치지 않는 이름은 전과 같음: 파일 {g[:2]}, 페이지 {h[:2]}",
                         g[:2] == ("follow", "사과.txt") and h[:2] == ("follow", "사과")))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
