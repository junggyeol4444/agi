"""Round 136(다시 짜기 ⑨): 컴퓨터 강점이 깎이지 않았는지 — 아기_성장_조사와_재설계안.txt 3-5.

사람처럼 자라는 건 배우는 순서·방식뿐이고, 사람의 한계(잊음·지침·느린 손·몇 시간 멈추는 잠)는 따라 하지 않는다
(사용자 12-08 "기억이 흐려지면 컴퓨터의 강점이 사라지잖아", 12-09 "컴퓨터의 강점을 뺴면 어떻게 하니").

  1. 안 잊고 바로 꺼냄: 평생 기억 장부는 쌓인 걸 지우지 않고(되돌리기는 저장 전에 꺼진 만큼만),
     많이 쌓여도 꺼내는 시간이 크게 늘지 않는다.
  2. 흐려지지 않음: 오래 지나도 기억 세기 그대로, 안 쓴 기억은 약해지지 않음.
  3. 사전이 집에 있음: 바탕화면의 사전 프로그램, 사전에서 찾기(집엔 인터넷 없음).
  4. 번역 잇기: 한 사물에 여러 언어 이름(사과=apple=リンゴ). 한국어·영어·일본어 사전 읽는 곳이 그대로 있음.
     집 사전 프로그램에서 다른 나라 말도 펴 보고 찾음(12-14 사용자 "이어 줘"): '사과'를 찾으면 apple이 같이 나오고,
     apple을 펴면 사과·リンゴ로 이어짐. 사람(보호자)이 고르는 낱말은 그대로 한국어 표제어만.
  5. 손이 빠름: 사람처럼 느리게 움직이기는 꺼져 있음(config.HUMAN_LIKE = False).
  6. 지치지 않음: 걸음마다 쉬지 않고 행동함, 피곤·지루함·집중 시간 칸이 없음.
  7. 잠은 멈춤이 아님: 잠이 걸음을 건너뛰거나 실제 시간을 기다리지 않음, 잠 뒤에 바로 이어 삶.
  8. 기억 잠금: 10분마다, 이전 판 2개(사용자 11-30).
  9. 나이 시계 없음: 오래 살았다는 것만으로 단계가 오르지 않음(겪어서 오름).
인터넷 없이(dict_loader를 복사하지 않아 내장 페이지), 임시 기억 파일만 씀.
"""
import inspect
import pathlib
import random
import re
import tempfile
import time

import baby
import computer_world as cw
import config
import long_memory as lm
import memory_vault
import recall_practice as rp


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name, flush=True)
    return bool(ok)


def main():
    results = []

    # 1. 평생 기억 장부
    with tempfile.TemporaryDirectory() as td:
        store = lm.ExperienceStore(str(pathlib.Path(td) / "ledger.sqlite"))
        words = [f"낱말{i}" for i in range(200)]
        n = 20000
        for i in range(n):
            store.append({"tick": i, "source": lm.SIM, "observation_schema": 4, "executed_action": "read",
                          "focus": words[i % len(words)], "n": i})
            if i == 999:
                store.commit()
                t0 = time.perf_counter()
                for w in words:
                    store.recall(word=w, limit=5)
                small = time.perf_counter() - t0
        store.commit()
        t0 = time.perf_counter()
        for w in words:
            store.recall(word=w, limit=5)
        big = time.perf_counter() - t0
        all_n = [ep["n"] for ep in store.iter_all()]
        results.append(check(f"평생 기억: {n}개를 쌓아도 하나도 안 지움(처음 것부터 그대로)",
                             store.count() == n and all_n == list(range(n))))
        hit = store.recall(word="낱말7", limit=3)
        results.append(check("평생 기억: 단어로 바로 꺼냄(가장 최근 것부터)",
                             [e["n"] for e in hit] == [n - 200 + 7, n - 400 + 7, n - 600 + 7]))
        results.append(check(f"평생 기억: 20배 쌓여도 꺼내는 시간이 크게 안 늚 ({small * 1000:.1f}ms → {big * 1000:.1f}ms)",
                             big <= max(5 * small, 0.05)))
        store.close()
    src = inspect.getsource(lm)
    results.append(check("평생 기억: 지우는 곳은 '저장 전에 꺼진 만큼 되돌리기' 하나뿐(상한 없음)",
                         src.count("DELETE") == 1 and "DELETE FROM episodes WHERE tick > ?" in src))

    # 2. 흐려지지 않음
    m = rp.RecallPractice(random.Random(3))
    m.learned("고래", 0)
    m.learned("상어", 0)
    s0 = m.strength("상어")
    m.consolidate(0, 1)                                    # 그날 밤 잠: 읽은 것을 굳힘
    s0 = m.strength("상어")
    for t in range(10, 2000, 7):
        m.reread("고래", t)
    m.consolidate(2, 10 ** 6)                              # 아주 오래 지나고 잠(그사이 '상어'는 안 씀)
    results.append(check("흐려지지 않음: 아주 오래 지나도, 다른 걸 많이 읽어도 안 쓴 기억 세기 그대로",
                         m.strength("상어") == s0 and m.strength("고래") > s0))

    # 3. 집의 사전 프로그램
    E = baby._sim_entries()
    w = cw.ComputerWorld(cw.SimSource(E), files=cw.SimFiles(cw.home_documents(E)), seed=3)
    w.step("home")
    ok_icon = cw.DICT_PROGRAM in w.screen.words and cw.INTERNET_LINK not in w.screen.words
    w.focus = cw.DICT_PROGRAM
    w.step("run")
    ok_open = w.screen.kind == "dict"
    word = E[0]["word"]
    w.focus = word
    w.step("search")
    ok_find = w.screen.kind == "results" and w.screen.source == "dict" and w.screen.words[:1] == [word]
    results.append(check("사전: 집 바탕화면에 사전 프로그램이 있고(인터넷은 없음) 사전에서 찾음",
                         ok_icon and ok_open and ok_find))

    # 4. 번역 잇기, 세 언어 사전 읽는 곳
    world = baby.World()
    got = baby.link_translations_into(world, ["apple", "water"], want_langs=("ko", "ja"))
    results.append(check("번역 잇기: 한 사물에 여러 언어 이름(apple=사과=リンゴ)",
                         got == 2 and world.objects["apple"].get("ko") == "사과"
                         and world.objects["apple"].get("ja") == "リンゴ" and world.objects["apple"].get("en") == "apple"
                         and {"en", "ko", "ja"} <= set(world.active_langs)))
    F = baby._foreign_entries()
    src = cw.SimSource(E, foreign=F)
    hw = cw.ComputerWorld(src, files=cw.SimFiles(cw.home_documents(E)), seed=3)
    hw.step("home")
    hw.focus = cw.DICT_PROGRAM
    hw.step("run")
    hw.focus = "사과"
    hw.step("search")
    found = list(hw.screen.words)
    page = src.page("apple") or {}
    results.append(check(f"집 사전: '사과'를 찾으면 apple도 나옴 {found}",
                         hw.screen.kind == "results" and found[:1] == ["사과"] and "apple" in found))
    results.append(check(f"집 사전: apple을 펴면 사과·リンゴ로 이어짐 ({page.get('text', '')[:20]})",
                         "사과" in page.get("links", ()) and "リンゴ" in page.get("text", "")))
    def dict_home(source):
        x = cw.ComputerWorld(source, files=cw.SimFiles(cw.home_documents(E)), seed=4)
        x.step("home")
        x.focus = cw.DICT_PROGRAM
        x.step("run")
        return list(x.screen.words)
    home_words, plain_words = dict_home(src), dict_home(cw.SimSource(E))
    results.append(check(f"집 사전: 첫 화면엔 한국어 낱말 뒤에 다른 나라 말 {cw.DICT_FOREIGN_SHOWN}개, 한국어 낱말 고르기는 그대로 "
                         f"{list(home_words[-cw.DICT_FOREIGN_SHOWN:])}",
                         home_words[:-cw.DICT_FOREIGN_SHOWN] == plain_words
                         and set(home_words[-cw.DICT_FOREIGN_SHOWN:]) <= set(src.foreign_titles())))
    results.append(check("집 사전: 사람(보호자)이 고르는 낱말은 그대로 한국어 표제어만",
                         set(src.all_titles()) >= {"apple", "water"} and "apple" not in src.titles()
                         and src.titles() == cw.SimSource(E).titles()))
    # 일본어 사전: 여기엔 받은 사전 파일이 없어(인터넷 안 씀) 가짜 로더로 길만 확인
    import sys
    import types
    fake = types.ModuleType("dict_loader_ja")
    fake.load_words = lambda pos_filter=None, limit=None, **k: [
        {"word": "水", "pos": "명사", "definition": "water", "category": None},
        {"word": "食べる", "pos": "동사", "definition": "to eat", "category": None}]
    sys.modules["dict_loader_ja"] = fake
    baby._FOREIGN_ENTRIES_CACHE.clear()
    try:
        src2 = cw.SimSource(E, foreign=baby._foreign_entries())
    finally:
        del sys.modules["dict_loader_ja"]
        baby._FOREIGN_ENTRIES_CACHE.clear()
    p2 = src2.page("水") or {}
    results.append(check("집 사전: 일본어 낱말(영어 뜻)도 펴 보고, 뜻의 영어 낱말로 이어짐(水 → water → 물)",
                         p2.get("text") == "water" and "water" in p2.get("links", ())
                         and "물" in (src2.page("water") or {}).get("links", ()) and "食べる" in src2.all_titles()))
    root = pathlib.Path(baby.__file__).resolve().parent
    lsrc = inspect.getsource(baby.load_dictionary_into)
    results.append(check("세 언어 사전: 한국어·영어·일본어 사전을 읽는 곳이 그대로 있음",
                         all(f"import {mod} as DL" in lsrc for mod in ("dict_loader", "dict_loader_en", "dict_loader_ja"))
                         and "lang='en'" in inspect.getsource(baby._make) and "lang='ja'" in inspect.getsource(baby._make)))

    # 5. 손이 빠름
    results.append(check("손: 사람처럼 느리게 움직이기는 꺼져 있음(config.HUMAN_LIKE = False)",
                         getattr(config, "HUMAN_LIKE", None) is False))

    # 6~9. 엔진
    with tempfile.TemporaryDirectory() as td:
        baby.MEMORY_FILE = str(pathlib.Path(td) / "memory.json")
        baby.set_setting("internet", False)
        random.seed(5)
        bb = baby.Baby()
        start = bb.lived
        evs = bb.live(150)
        results.append(check(f"지치지 않음: 150걸음 내내 걸음마다 행동함 ({bb.lived - start}걸음)",
                             bb.lived - start == 150 and len(evs) == 150))
        tired = re.compile(r"fatigue|tired|bored|boredom|attention_span|stamina|피곤|지루", re.I)
        names = [k for k in vars(bb) if tired.search(k)] + [k for k in vars(config) if tired.search(k)]
        results.append(check(f"지치지 않음: 피곤·지루함·집중 시간 칸 없음 {names}", not names))

        before = bb.lived
        t0 = time.perf_counter()
        bb._sleep(bb.lived)
        slept = time.perf_counter() - t0
        results.append(check(f"잠: 걸음을 건너뛰지 않고 실제로 기다리지 않음 ({slept:.2f}초)",
                             bb.lived == before and "time.sleep" not in inspect.getsource(baby.Baby._sleep)))
        bb.live(5)
        results.append(check("잠: 잠 뒤에 바로 이어 삶", bb.lived == before + 5))

        stage = bb._growth_stage()["id"]
        bb.lived += 10 ** 6                                  # 아주 오래 산 것처럼(겪은 건 그대로)
        results.append(check("나이 시계 없음: 오래 살았다는 것만으로 단계가 안 오름",
                             bb._growth_stage()["id"] == stage))
        bb.lived -= 10 ** 6
        bb._close_long_memory()

    results.append(check("기억 잠금: 10분마다, 이전 판 2개(사용자가 정한 값 그대로)",
                         memory_vault.SEAL_INTERVAL == 600 and memory_vault.KEEP == 2))

    ok = all(results)
    print(f"{sum(results)}/{len(results)} 통과", flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
