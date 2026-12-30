"""들은 말에 하는 대답의 새로움은 들은 말 전체에서 시험(진행기록 164).

  1. 들은 말 여기저기서 몸 동작 일곱 가지를 해 보고 다 안 통했으면, 처음 듣는 말투에서도 몸 동작을 새로 쳐 주지 않음 —
     '그냥'(하던 대로). (163까지는 말투마다 새로움을 다시 쳐서 몸 동작을 돌아가며 함.)
  2. 아직 들은 말에 해 본 적 없는 반응은 처음 듣는 말투에서 여전히 끌림(처음엔 해 봄).
  3. 그 말투에서 통한 것은 대체로 안 통해도 그 말투에서 또 함(이긴 건 또 함).
"""
import random

import language_learning as ll


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


def main():
    results = []
    body = ["몸:읽기", "몸:누르기", "몸:뒤로", "몸:찾기 칸", "몸:실행", "몸:처음 화면", "몸:글자 치기"]
    allowed = [ll.JUST] + body
    f = ll.FrameLearner(rng=random.Random(64))
    for i, o in enumerate(body * 2):                     # 들은 말 열네 군데에서 몸 동작을 두 번씩 해 봄 — 다 안 통함
        f.update(f"들은 말 {i} _ 이야기", o, False, tick=i)
    fresh = f.choose("처음 듣는 _ 말투 하나", allowed=allowed, heard=True)
    results.append(check(f"다 안 통한 몸 동작은 처음 듣는 말투에서도 새로 쳐 주지 않음: '{fresh}'", fresh == ll.JUST))

    g = ll.FrameLearner(rng=random.Random(64))
    first = g.choose("처음 듣는 _ 말투 하나", allowed=allowed, heard=True)
    results.append(check(f"들은 말에 아직 해 본 적 없는 반응은 끌림: '{first}'", first in body))

    f.update("시계 _ 켜 봐", "몸:실행", True, tick=20)
    again = f.choose("시계 _ 켜 봐", allowed=allowed, heard=True)
    results.append(check(f"그 말투에서 통한 것은 또 함: '{again}'", again == "몸:실행"))
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
