"""글자 치기는 끄적이기부터 — 다시 짜기 ⑤(아기_성장_조사와_재설계안.txt 4장), 2026-12-14 사용자 "손 쪽만 먼저".

  사람 아이는 18개월에 끄적이고 글자는 한참 뒤에 쓴다. 집 PC의 키보드는 두벌식(글쇠 하나에 글자 하나, 입력기가 모아 글로).
  아기는 어느 글쇠가 무슨 글자인지 모른 채 시작한다: 마음에 둔 말이 있어도 모르는 글자는 아무 글쇠나 누르고, 마음에 둔
  말이 없으면 몇 개를 마구 누른다(끄적이기). 메모장에 나온 글자를 보며 글쇠를 익히고, 익힌 글자만 제대로 쳐진다.
  익힌 건 잊지 않는다(컴퓨터 강점). 가짜 부모(사람 손)가 치는 건 그대로, 말하기(묻기)는 이 손을 거치지 않는다.

  1. 키보드: 두벌식 글쇠, 모든 한글 글자(11172개)와 사전 낱말을 글쇠 글자로 나눴다 모으면 그대로.
  2. 처음 손: 아는 글쇠 없음, '사과'를 치려 하면 '사과'가 안 나옴(끄적임), 익힌 것은 키보드와 맞음.
  3. 마음에 둔 말이 없으면 1~SCRIBBLE_MAX개를 마구 누름.
  4. 끄적이다 보면 아는 글쇠가 늘고, 그 말의 글자를 다 익히면 그대로 나옴. 일부만 알면 아는 글자만 맞게.
  5. 글자가 안 보이는 곳(사전 페이지)에서 치면 아무것도 안 나오고 익히지도 않음.
  6. 사람 손이 치는 건 그대로(글쇠를 안 거침).
  7. 저장했다 다시 켜도 익힌 글쇠 그대로.
"""
import pathlib
import random
import tempfile


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    import computer_world as cw
    import baby

    # 1. 키보드
    bad = [chr(0xAC00 + n) for n in range(11172) if cw.compose(cw.jamo_seq(chr(0xAC00 + n))) != chr(0xAC00 + n)]
    words = ["사과", "닭이", "값어치", "의자", "괜찮아", "읽어", "앉아", "시계.exe", "apple"]
    back = [cw.compose(cw.jamo_seq(w)) for w in words]
    results.append(check(f"키보드: r→{cw.KEYBOARD['ko:r']} k→{cw.KEYBOARD['ko:k']} R→{cw.KEYBOARD['ko:R']}, "
                         f"한글 글자 11172개 중 안 맞는 것 {len(bad)}개, '괜찮아' → {cw.jamo_seq('괜찮아')} → {back[4]}",
                         not bad and back == words and cw.KEYBOARD["ko:r"] == "ㄱ"))

    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(3)
        b = baby.Baby()
        b.live(2)
        env = b._env
        env.person.talk_rate = 0.0
        env.person.AWAY_RATE = 0.0
        if getattr(env, "friend", None) is not None:
            env.friend.VISIT_RATE = 0.0

        def type_once(word, screen=None):
            env.screen = screen or env._launch("프로그램/메모장.exe")
            env.focus = word
            env.type_keys = b._hand_keys_for(word, env)
            env.step("type")
            b._learn_hand(env, word)
            return env.screen.typed[-1] if env.screen.kind == "file" and env.screen.typed else None

        # 2. 처음 손
        known0 = dict(b._known_keys())
        first = type_once("사과")
        learned = b.hand_state
        right = all(cw.KEYBOARD[k] == max(seen, key=seen.get) for k, seen in learned.items())
        results.append(check(f"처음 손: 아는 글쇠 {len(known0)}개, '사과'를 치려 하니 '{first}', 익힌 글쇠 {len(learned)}개 키보드와 맞음({right})",
                             not known0 and first != "사과" and learned and right))

        # 3. 마음에 둔 말 없이 끄적이기
        lens = []
        for _ in range(30):
            env.screen = env._launch("프로그램/메모장.exe")
            env.focus = None
            keys = b._hand_keys_for(None, env)
            lens.append(len(keys))
            env.type_keys = keys
            env.step("type")
            b._learn_hand(env, None)
        results.append(check(f"끄적이기: 마음에 둔 말 없이 누른 글쇠 수 {min(lens)}~{max(lens)}개(1~{baby.SCRIBBLE_MAX})",
                             1 <= min(lens) and max(lens) <= baby.SCRIBBLE_MAX))

        # 4. 끄적이다 보면 늘고, 다 익히면 그대로
        word = "사과"
        need = set(cw.jamo_seq(word))
        tries, outs = 1 + len(lens), []             # 처음 한 번 + 끄적인 것부터 센다
        while tries < 3000 and not need <= set(b._known_keys()):
            outs.append(type_once(word))
            tries += 1
        got = type_once(word)
        part_word = "사과나무"                      # ㄴ·ㅜ·ㅁ은 아직 모를 수 있음
        known = b._known_keys()
        part = type_once(part_word)
        part_ok = all((ch in known) <= (i < len(cw.jamo_seq(part or "")) and cw.jamo_seq(part)[i] == ch)
                      for i, ch in enumerate(cw.jamo_seq(part_word)))
        results.append(check(f"익히기: 처음부터 {tries}번 쳐 보니 '{word}' 글자를 다 앎(그 사이 '{word}' 쳐 본 것 예: {outs[:3]}), 그 뒤 '{got}'; "
                             f"'{part_word}' → '{part}'(아는 글자는 맞게: {part_ok})",
                             need <= set(b._known_keys()) and got == word and part_ok))

        # 5. 글자가 안 보이는 곳
        before = {k: dict(v) for k, v in b.hand_state.items()}
        env.screen = env._launch("프로그램/" + cw.DICT_PROGRAM)
        env.focus = "사과"
        env.step("follow")
        page = (env.screen.kind, env.screen.title)
        env.type_keys = b._hand_keys_for("바다", env)
        obs, *_ = env.step("type")
        b._learn_hand(env, "바다")
        results.append(check(f"사전 페이지{page}에서 치면 {obs[1]}, 나온 글자 {env.last_typed}, 익힌 것 그대로({b.hand_state == before})",
                             page[0] == "page" and obs[1] == "chg:same" and env.last_typed is None and b.hand_state == before))

        # 6. 사람 손
        env.screen = env._launch("프로그램/메모장.exe")
        env.step("type", query="바다")
        results.append(check(f"사람 손이 '바다'를 치면 {env.screen.typed}", env.screen.typed == ["바다"]))

        # 7. 저장했다 다시 켜기
        keep = {k: dict(v) for k, v in b.hand_state.items()}
        b.save()
        b._close_long_memory()
        b2 = baby.Baby()
        b2.load_recovering()
        results.append(check(f"다시 켜도 익힌 글쇠 {len(b2._known_keys())}개 그대로", b2.hand_state == keep and b2._known_keys()))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
