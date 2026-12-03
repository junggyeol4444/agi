"""빌려 온 버릇 다시 보기 시험 — 비슷한 말투에서 빌려 온 버릇이 이 말투에선 틀렸으면 더는 빌리지 않는다.

  근거: 아이도 따로 익힌 말이 일반 규칙을 막는다(went를 익히면 goed를 안 함 — Marcus 외 1992).
  전에는 '_ 페이지 열어줘'(페이지를 열어 달라)가 뒷말이 같은 '_ 파일 열어줘'에서 '파일을 열면 된다'를 빌려 와서,
  파일이 아니라는 말을 일곱 번 들어도 계속 파일을 열었다(사전 세상 씨앗 21, 그 부탁 7번 모두 못 함).

  1. 아직 이 말투로 겪은 게 없으면 빈자리 뒤 말이 모두 같은 말투의 화면(파일)과 이름 꼬리(.txt)를 빌려 옴
     ('_ ~류 파일 열어줘' ← '_ 파일 열어줘').
  2. 끝말만 같고 가르는 말이 다르면 빌리지 않음('_ 페이지 열어줘'는 '_ 파일 열어줘'에서 안 빌림 — 132차 1e).
  3. 이 말투에서 빌려 온 화면이 두 번 넘게 아니었으면 빌리지 않음(화면 종류·꼬리 모두) — 그 화면은 빼고 다시 찾아봄.
  4. 이 말투로 맞은 화면이 생기면 그걸 씀. 빌려 준 말투는 그대로.
  5. 엔진: '_ 페이지 열어줘'는 '파일'만 보여 줄 화면으로 보지 않고 다른 것도 찾아봄. 무엇을 할지(찾기)는 끝말이 같은
     말투에서 그대로 빌림.
"""
import pathlib
import random
import tempfile


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    import language_learning as ll
    f = ll.FrameLearner(random.Random(3))
    for _ in range(5):
        f.learn_target("_ 파일 열어줘", "file")
        f.learn_form("_ 파일 열어줘", ".txt")
        f.update("_ 파일 열어줘", "find", True, 1)
    same = "_ ~류 파일 열어줘"
    page = "_ 페이지 열어줘"
    first = (f.target_kind(same), dict(f.form_counts(same)))
    results.append(check(f"빈자리 뒤 말이 모두 같으면 빌려 옴 {first}", first == ("file", {".txt": 5})))

    other = (f.target_kind(page), dict(f.form_counts(page)), round(f.belief(page)["find"], 2))
    results.append(check(f"가르는 말이 다르면 화면·꼬리는 안 빌림 {other[:2]}, 찾기는 끝말이 같은 말투에서 빌림({other[2]})",
                         other[:2] == (None, {}) and other[2] > 0.5))

    f.learn_not_target(same, "file")
    one = f.target_kind(same)
    f.learn_not_target(same, "file")
    two = (f.target_kind(same), dict(f.form_counts(same)), sorted(f.ruled_out(same)))
    results.append(check(f"한 번 아니면 아직 빌림({one}), 두 번 아니면 안 빌림 {two}",
                         one == "file" and two == (None, {}, ["file"])))

    f.learn_target(page, "page")
    mine = (f.target_kind(page), f.target_kind("_ 파일 열어줘"))
    results.append(check(f"이 말투로 맞은 화면이 생기면 그걸 씀, 빌려 준 말투는 그대로 {mine}",
                         mine == ("page", "file")))

    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("world", "computer")
        random.seed(73)
        bb = baby.Baby()
        bb.live(2)
        m, fl = bb._language()
        for _ in range(5):
            fl.learn_target("_ 파일 열어줘", "file")
        bb.current_goal = {"word": "고래", "since": bb.lived, "from": "simulation", "frame": same}
        borrowed = bb._goal_kinds()
        bb.current_goal = {"word": "고래", "since": bb.lived, "from": "simulation", "frame": page}
        own = bb._goal_kinds()
        results.append(check(f"엔진: '_ ~류 파일 열어줘'는 빌려 온 {borrowed}, '_ 페이지 열어줘'는 {own}",
                             borrowed == ("file",) and "page" in own and len(own) > 1))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
