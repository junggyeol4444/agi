"""아는 이름은 통째로 알아듣기 시험 — '시계 켜 줘'를 '시'+'계'로 듣지 않는다.

  근거: 아기는 아는 낱말(자기 이름·'엄마')을 덩어리로 알아듣고, 그걸 발판 삼아 옆 말을 나눈다(Bortfeld 외 2005).
  전에는 사전 글을 많이 읽을수록 끝 글자를 토씨처럼 떼어 냈다('시계'→'시'+'~계', '동물'→'동'+'~물') —
  '시'·'동'도 사전에 있는 말이고 '계'·'물'은 여러 말 뒤에 붙어 봤기 때문. 그래서 사람이 '시계 켜 줘' 하면 없는 '시'를 찾았다.

  1. 사전에 있는 말(시계·동물)은 끝 글자가 여러 말 뒤에 붙어 봤어도 통째로 둠.
  2. 그래도 토씨는 뗌: '시계가' → '시계'+'~가', '학교에서' → '학교'+'~에서'.
  3. 사전에 없어도 겪어서 아는 이름(화면에서 본 파일 '주사위')은 통째로 — 알기 전엔 '주사'+'~위'로 뗐음.
  4. 엔진: 머릿속 지도에 '시계.exe'를 본 적 있으면 '시계 켜줘'를 듣고 '시계'를 할 일로 잡음(틀은 '_ 켜줘'),
     본 적 없으면(사전에도 없으면) '시'+'~계'로 나눠 들어 화면의 '시계'와 맞지 않으니 무엇에 대한 말인지 모름
     (진행기록 143 — 전엔 '시'를 붙잡았다. 이제 가리킨 것·같이 보는 것·아는 것이 아닌 말은 붙잡지 않음).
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

    # 1·2. 사전에 있는 말
    m = ll.Morphology({"시계", "시", "세계", "세", "관계", "관", "단계", "단", "동물", "동", "식물", "식", "선물", "선",
                       "학교", "책"})
    for w in ("세계", "관계", "단계", "시계", "동물", "식물", "선물", "세계가", "관계가", "단계가", "동물이", "식물이",
              "책이", "학교에서", "집에서", "책에서", "세계에서"):
        m.observe(w)
    whole = (m.split("시계"), m.split("동물"))
    results.append(check(f"사전에 있는 말은 끝 글자가 여러 말 뒤에 붙어 봤어도 통째로 {whole} "
                         f"('계' {m.productivity('계')}곳, '물' {m.productivity('물')}곳에 붙어 봄)",
                         whole == (("시계", ""), ("동물", "")) and m.productivity("계") >= 2
                         and m.productivity("물") >= 2))
    parts = (m.split("시계가"), m.split("학교에서"), m.split("동물이"))
    results.append(check(f"토씨는 그대로 뗌 {parts}",
                         parts == (("시계", "가"), ("학교", "에서"), ("동물", "이"))))

    # 3. 겪어서 아는 이름
    n = ll.Morphology({"주사", "단", "본"})
    for w in ("단위", "본위", "주사위"):
        n.observe(w)
    before = n.split("주사위")
    n.add_names(["주사위"])
    after = n.split("주사위")
    results.append(check(f"사전에 없어도 겪어서 아는 이름은 통째로: 알기 전 {before} → 안 뒤 {after}",
                         before == ("주사", "위") and after == ("주사위", "")))

    # 4. 엔진
    import baby
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        random.seed(53)
        bb = baby.Baby()
        bb.live(2)
        env = bb._active_world()
        lm, f = bb._language()
        lm.prior.discard("시계")                      # 사전에 없는 경우를 보려고(내장 세상)
        for w in ("세계", "관계", "단계", "세계가", "관계는", "단계를", "시", "세", "관", "단"):
            lm.observe(w)
        bb.pending_utterance = {}
        bb._maps()["seen"].clear()                    # 아직 아무 화면도 기억에 없을 때(바탕화면에 '시계.exe' 아이콘이 있어서
        bb._hear_utterance("시계 켜줘", "simulation", env)   # 몇 걸음만 살아도 본 이름이 된다 — 2026-12-09 집이 윈도우처럼)
        unseen = (bb.pending_utterance or {}).get("word")
        bb.pending_utterance = {}
        bb.current_goal = {}
        bb._maps()["seen"]["files:프로그램"] = {"시계.exe": [1, 0], "주사위.exe": [1, 0]}
        bb._hear_utterance("시계 켜줘", "simulation", env)
        pend = bb.pending_utterance or {}
        results.append(check(f"엔진: 본 적 없으면 '{unseen}', 화면에서 '시계.exe'를 본 뒤엔 '{pend.get('word')}'"
                             f"(틀 '{pend.get('frame')}')",
                             unseen is None and pend.get("word") == "시계" and pend.get("frame") == "_ 켜줘"))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
