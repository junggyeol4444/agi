"""예시를 보고 방법 배우기(method_learning.py) 시험 — 만들어 둔 해독기 없이.

확인하는 것:
  1. 'abc → def' 같은 예시에서 조작 잇기를 스스로 찾아 '배운 방법'으로 간직한다(어디서 배웠는지 이름).
  2. 읽은 글로 '말 같음'을 배우고, 말 같지 않은 글을 수수께끼로 남긴다(보통 글은 수수께끼로 안 봄).
  3. 배운 방법의 모양(값만 바꿔서)으로 다른 값의 암호도 푼다.
  4. 예시 없이도 스스로 조작을 이어 붙여 푼다(뒤집기·거울·숫자→글자 등), 찾은 방법은 배운 방법이 된다.
  5. 한 번에 못 풀면 잊지 않고 다음에 아직 안 해 본 방법으로 이어서 푼다(몇 번째에 풀었는지 남김).
  6. 어떤 생김새의 글에 어떤 방법이 맞는지 배워서, 다음 비슷한 글은 그 방법부터 써 본다.
  7. 저장했다가 되살려도 그대로다.
"""
import method_learning as ml

ENG = """the cat sat on the mat and the dog ran to the park. the sun is hot and the sky is blue.
a cat and a dog like to play in the garden. we read books and learn new words every day.
the bird can fly over the tree and sing a song. someone wrote a letter to a friend today.
hello my friend, how are you. the children walk to school in the morning.
my mother cooks dinner for the family. the river runs to the sea and the fish swim in it.
there is a small house near the forest. people work hard and rest at night.
the moon is bright and the stars shine. we have a meeting at the office tomorrow.
please open the window because it is warm. the train leaves the station at noon.
this is a good day to learn something new. the teacher reads a story to the class."""

KOR = """나는 아침에 밥을 먹었습니다. 고래는 바다에 사는 큰 동물입니다. 오늘은 날씨가 아주 좋습니다.
우리는 책을 읽고 새로운 말을 배웁니다. 친구가 학교에 갔습니다. 새가 하늘을 날아갑니다.
나는 물을 마셨습니다. 어머니가 저녁을 만들었습니다. 아이들이 공원에서 놀고 있습니다.
강물은 바다로 흘러갑니다. 숲 가까이에 작은 집이 있습니다. 사람들은 낮에 일하고 밤에 쉽니다.
달이 밝고 별이 빛납니다. 내일 회사에서 회의가 있습니다. 창문을 열어 주세요.
기차는 정오에 역을 떠납니다. 선생님이 아이들에게 이야기를 읽어 줍니다. 오늘은 무엇을 배울까요.
고양이가 의자 위에서 잠을 잡니다. 겨울에는 눈이 많이 옵니다. 여름에는 바다에 갑니다.
할머니는 시장에서 과일을 샀습니다. 동생이 그림을 그렸습니다. 우리는 함께 노래를 불렀습니다."""


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return ok


def solve_all(m, limit=600, budget=12):
    got = []
    for _ in range(limit):
        if not m.puzzles:
            break
        r = m.work(budget=budget)
        if r and r.get("solved"):
            got.append(r)
    return got


def main():
    results = []
    m = ml.MethodLearner()
    for _ in range(3):
        m.observe(ENG, "영어 글")
        m.observe(KOR, "한국어 글")
    results.append(check("보통 글은 수수께끼로 안 봄(읽기만 함)", not m.puzzles))

    ev = m.observe("카이사르 암호는 글자를 밀어서 쓴다. 예: abc → def, hello → khoor", "카이사르 암호")
    learned = [x for x in ev if x[0] == "learned"]
    t = m.tools.get(learned[0][1]) if learned else None
    results.append(check("예시에서 방법을 배움(밀기 3)", t is not None and t["steps"] == "shift:latin:3"
                         and t["name"] == "카이사르 암호" and len(t["examples"]) == 2))
    results.append(check("예시 쪽 글은 수수께끼로 안 봄", not any(x[0] == "puzzle" and "khoor" in x[1] for x in ev)))

    # 1) 배운 방법의 모양으로(값을 바꿔) 푼다: 'abc → def'는 감추는 쪽이라, 풀려면 반대로 밀어야 한다
    ev = m.observe("someone wrote this: wkh grj udq wr wkh sdun today", "게시판")
    results.append(check("이상한 글을 수수께끼로 남김", any(x[0] == "puzzle" and "wkh" in x[1] for x in ev)))
    got = solve_all(m)
    r = next((g for g in got if "wkh" in g["text"]), None)
    results.append(check("배운 방법의 모양으로 풂", r is not None and r["answer"].startswith("the dog ran to the")
                         and r["how"] == "배운 방법의 모양"))

    # 2) 다른 값(밀기 5)도 같은 모양으로
    m.observe("another note: ymj itl wfs yt ymj ufwp", "게시판")
    got = solve_all(m)
    r = next((g for g in got if "ymj" in g["text"]), None)
    results.append(check("다른 값의 같은 암호도 풂", r is not None and "the dog ran to the park" in r["answer"]))

    # 3) 예시 없이 스스로: 거울(a↔z), 한글 뒤집기, 숫자→글자 순서
    m.observe("note: gsv xzg hzg lm gsv nzg", "게시판")
    m.observe("메모 다니습었먹 을밥 는나", "게시판")
    m.observe("code: 8 5 12 12 15 / 13 25 / 6 18 9 5 14 4", "게시판")
    got = solve_all(m)
    answers = {g["answer"] for g in got}
    results.append(check("예시 없이 거울로 풂", "the cat sat on the mat" in answers))
    results.append(check("예시 없이 뒤집어서 풂", any("나는 밥을 먹었습니다" in a for a in answers)))
    results.append(check("예시 없이 숫자를 글자로 풂", "hello my friend" in answers))
    results.append(check("스스로 찾은 방법도 간직", any(t["how"] == "스스로 이어 붙여서" for t in m.tools.values())))

    # 4) 한 번에 못 풀면 잊지 않고 이어서(한 번에 2개씩만 해 봄)
    m2 = ml.MethodLearner()
    for _ in range(3):
        m2.observe(ENG, "영어 글")
    m2.observe("note: aol kvn yhu av aol whyr", "게시판")      # 7칸 민 것(예시 없음)
    first = m2.work(budget=2)
    kept = (not first["solved"]) and "aol kvn yhu av aol whyr" in m2.puzzles
    got = solve_all(m2, budget=2)
    r = got[0] if got else None
    results.append(check("못 풀면 남기고 다음에 안 해 본 방법으로 이어서 풂", kept and r is not None and r["tries"] > 2
                         and r["answer"] == "the dog ran to the park"))

    # 5) 생김새에 맞는 방법부터: 그 방법이 맞았던 생김새의 새 글은 첫 시도에 풂
    m2.observe("note: dl ylhk ivvrz", "게시판")     # we read books(7칸)
    r = m2.work(budget=1)
    results.append(check("생김새에 맞았던 방법부터 써 봄", r is not None and r.get("solved") and r["tries"] == 1))

    # 6) 저장·되살리기
    st = m.snapshot()
    m3 = ml.MethodLearner()
    m3.restore(st)
    results.append(check("저장했다 되살려도 그대로", m3.tools == m.tools and m3.solved == m.solved
                         and m3.sense.likeness("the dog ran") == m.sense.likeness("the dog ran")))

    print(f"{sum(results)}/{len(results)} 통과")
    for k, v in m.view().items():
        print(k, v)
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
