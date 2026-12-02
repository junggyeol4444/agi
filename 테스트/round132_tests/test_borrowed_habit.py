"""빌려 온 버릇 다시 보기 시험 — 비슷한 말투에서 빌려 온 버릇이 이 말투에선 틀렸으면 더는 빌리지 않는다.

  근거: 아이도 따로 익힌 말이 일반 규칙을 막는다(went를 익히면 goed를 안 함 — Marcus 외 1992).
  전에는 '_ 페이지 열어줘'(페이지를 열어 달라)가 뒷말이 같은 '_ 파일 열어줘'에서 '파일을 열면 된다'를 빌려 와서,
  파일이 아니라는 말을 일곱 번 들어도 계속 파일을 열었다(사전 세상 씨앗 21, 그 부탁 7번 모두 못 함).

  1. 아직 이 말투로 겪은 게 없으면 비슷한 말투의 화면(파일)과 이름 꼬리(.txt)를 빌려 옴.
  2. 이 말투에서 그 화면이 두 번 넘게 아니었으면 빌리지 않음(화면 종류·꼬리 모두) — 그 화면은 빼고 다시 찾아봄.
  3. 이 말투로 맞은 화면(페이지)이 생기면 그걸 씀. 빌려 준 말투('_ 파일 열어줘')는 그대로 파일.
  4. 엔진: 부탁받은 일에서 보여 줄 화면이 빌려 온 '파일'뿐이다가, 파일이 두 번 아니었던 뒤엔 파일을 빼고 찾아봄.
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
    page = "_ 페이지 열어줘"
    first = (f.target_kind(page), dict(f.form_counts(page)))
    results.append(check(f"처음엔 비슷한 말투에서 빌려 옴 {first}", first == ("file", {".txt": 5})))

    f.learn_not_target(page, "file")
    one = f.target_kind(page)
    f.learn_not_target(page, "file")
    two = (f.target_kind(page), dict(f.form_counts(page)), sorted(f.ruled_out(page)))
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
        bb.current_goal = {"word": "고래", "since": bb.lived, "from": "simulation", "frame": page}
        before = bb._goal_kinds()
        fl.learn_not_target(page, "file")
        fl.learn_not_target(page, "file")
        after = bb._goal_kinds()
        results.append(check(f"엔진: 보여 줄 화면 {before} → 파일이 두 번 아니었던 뒤 {after}",
                             before == ("file",) and "file" not in after and "page" in after))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
