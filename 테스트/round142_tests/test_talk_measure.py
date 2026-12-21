"""Round 142: 주고받기 셈(다시 짜기 ⑧ — 재설계안 3-4)이 손으로 만든 일들에서 맞게 세나, 그리고 시뮬에서 실제로 모이나.

  1. 주고받기: 사이가 2걸음 넘으면 끊김, 아기·사람 둘 다 든 묶음만, 한 번에 차례 수·가장 흔한 길이·가장 긴 것,
     아기가 먼저 시작한 비율, 아기가 두 차례 이상인 묶음, 잇달아 한 말은 한 차례
  2. 되묻기·고쳐 말하기: 사람이 '뭐라고?'/'응?' → 아기가 2걸음 안에 다시 말함(다르게 = 고쳐 말함), 아기가 사람 말을 받아 되물음
  3. 물음·누가·뭐·어디·왜 물음(글로 봄 — 물음 칸으로 한 말이라도 묻는 말이 아니면 안 셈)
  4. 같이 본 것 이름: 이름 들은 뒤 처음 써 본 것만(전에 쓰던 말은 안 셈), 사전 낱말(bases)이 있으면 그걸로
  5. 혼잣말은 차례가 아님(따로 셈), 부탁 끝남·해냄
  6. 처음 생긴 걸음(순서), 앞 절반·뒤 절반
  7. 시뮬에서 300걸음 살며 실제로 모임(재는 도구 measure_turns.py — 인터넷 없이, 내장 글)
"""
import json
import os
import subprocess
import sys

import talk_measure as tm

ok = 0


def check(name, cond, detail=""):
    global ok
    print(("통과 " if cond else "실패 ") + name + (f" ({detail})" if detail else ""), flush=True)
    assert cond, name
    ok += 1


def B(t, text, kind="say", **k):
    return dict({"tick": t, "who": "baby", "kind": kind, "text": text}, **k)


def P(t, text, kind="utter", **k):
    return dict({"tick": t, "who": "person", "kind": kind, "text": text}, **k)


# 1) 주고받기
ev = [P(1, "사과네", "label", word="사과"), B(2, "사과"), P(3, "응, 사과"), B(4, "사과 줘"),   # 사람이 시작한 4차례
      B(10, "배?"), P(11, "배 맞아"),                                                     # 아기가 시작한 2차례
      P(20, "이거 열어 봐"),                                                               # 혼자(사람만) — 안 셈
      B(30, "물"), P(33, "물?"),                                                           # 3걸음 사이: 끊김 — 안 셈
      B(40, "책"), P(41, "책이네"), B(43, "책 읽어")]                                       # 아기 시작 3차례
m = tm.measures(ev)
check("주고받기 수·말·한 번에 차례 수", m["주고받기"] == 3 and m["말"] == 12 and m["한 번에 차례 수"] == 3.0,
      f"{m['주고받기']} {m['말']} {m['한 번에 차례 수']}")
check("가장 흔한 길이·가장 긴 것", m["가장 흔한 길이"] == 2 and m["가장 긴 주고받기"] == 4,
      f"lens 4,2,3 → 흔한 {m['가장 흔한 길이']}(같으면 작은 것), 긴 {m['가장 긴 주고받기']}")
check("아기가 먼저 시작한 비율·두 차례 이상", m["아기가 먼저 시작"] == 2 and m["아기가 먼저 시작한 비율"] == 0.667
      and m["아기가 두 차례 이상인 주고받기"] == 2, f"{m['아기가 먼저 시작']} {m['아기가 먼저 시작한 비율']}")
# 잇달아 한 말은 한 차례: 사람이 같은 귀띔을 세 번 되풀이해도 차례는 하나
evr = [P(1, "바탕화면으로 가 봐"), P(2, "바탕화면으로 가 봐"), P(3, "바탕화면으로 가 봐"), B(4, "바탕"), P(5, "응, 바탕화면"),
       B(6, "바탕화면")]
mr = tm.measures(evr)
check("잇달아 한 말은 한 차례", mr["말"] == 6 and mr["주고받기"] == 1 and mr["가장 긴 주고받기"] == 4
      and mr["아기가 두 차례 이상인 주고받기"] == 1, f"말 {mr['말']} 차례 {mr['가장 긴 주고받기']}")

# 2) 되묻기·고쳐 말하기
ev2 = [B(1, "사가"), P(2, "뭐라고?"), B(3, "사과"),          # 되물으니 고쳐 말함
       B(10, "배"), P(11, "응?", "answer"), B(12, "배"),        # 되물으니 같은 말을 다시 함(다시 말함, 고친 건 아님)
       B(20, "물"), P(21, "뭐라고?"),                             # 되물었는데 말 안 함(3걸음 뒤에 말함)
       B(25, "물 줘"),
       P(30, "사과 열어 봐", about="사과"), B(31, "사과?", "ask"),  # 사람 말을 받아 되물음
       P(40, "배네", "label", word="배"), B(41, "물?", "ask"),        # 다른 것에 대해 물음: 되물음 아님
       P(50, "이건 책이야"), B(51, "뭐라고?")]                     # 아기가 '뭐라고?'
m2 = tm.measures(ev2)
check("사람이 되물음·다시 말함·고쳐 말함", (m2["사람이 되물음"], m2["되물은 뒤 다시 말함"], m2["그중 고쳐 말함"]) == (3, 2, 1),
      str((m2["사람이 되물음"], m2["되물은 뒤 다시 말함"], m2["그중 고쳐 말함"])))
check("아기가 되물음", m2["아기가 되물음"] == 2, str(m2["아기가 되물음"]))

# 3) 물음 — 묻는 끝('?'이나 '뭐야'처럼 그 낱말로 끝남)이 있어야. 누가·뭐·어디·왜는 무엇을 묻는 것만(맨 '뭐?'·되묻기 빼고)
ev3 = [B(1, "사과 뭐야?", "ask"), B(5, "사과", "ask"), B(9, "왜 사과?"), B(13, "어디 있어?"), B(17, "사과 있어?"),
       B(21, "뭐?"), B(25, "뭐 검색해 봐"), B(29, "사과 뭐야")]
m3 = tm.measures(ev3)
check("물음·누가·뭐·어디·왜 물음", m3["아기 물음"] == 6 and m3["누가·뭐·어디·왜 물음"] == 4,
      f"물음 {m3['아기 물음']}(물음 칸으로 한 '사과'·'뭐 검색해 봐'는 안 셈), 누가·뭐·어디·왜 {m3['누가·뭐·어디·왜 물음']}"
      f"('뭐?'는 안 셈)")
# 이정표 뜻대로: 이어 말하기·대화
heard = ["이건 시계야"]
c1 = tm.is_combination(B(2, "사과 줘"))
c2 = tm.is_combination(B(2, "이건 시계야"), heard)                     # 방금 들은 말 그대로 따라 함
c3 = tm.is_combination(B(2, "제목 없음", nwords=1, nitems=1))           # 띄어 쓴 이름 하나
c4 = tm.is_combination(B(2, "시계 켜 봐", nwords=1, nitems=3), heard)
c5 = tm.is_combination(B(2, "물체의 넓이를 크게 하다.", nwords=2, nitems=4, why=tm.READ_ALOUD))
c6 = tm.is_combination(B(2, "그래 뭐라고", nitems=2, bases=["그래"]))     # 대답 말 + 되묻는 말: 내용 낱말 없음
w1 = tm.is_wh_question(B(2, "그래 뭐라고", nitems=2))
w2 = tm.is_wh_question(B(2, "시계가 뭐야?", nitems=2), ["시계가 뭐야?"])
check("두 낱말(이어 말하기): 낱말+다른 말 — 들은 말 따라 하기·이름 하나·읽은 글 말하기는 아님. 누가·뭐·어디·왜도 "
      "'뭐라고'·들은 말 그대로는 아님", c1 and not c2 and not c3 and c4 and not c5 and not c6 and not w1 and not w2,
      f"'사과 줘' {c1}, 따라 함 {c2}, '제목 없음' {c3}, '시계 켜 봐' {c4}, 읽은 글 {c5}, '그래 뭐라고' {c6}/{w1}, "
      f"따라 묻기 {w2}")
# 따라 한 말은 두 낱말 아님(Bloom 외 1974 — 줄여 되풀이, 사이 다섯 말까지)·되묻는 말 + 일부 되풀이도 아님(진행기록 128)
ev7 = [P(1, "시계 켜 봐, 시계는 프로그램이야"), B(2, "뭐라고?"), P(3, "몰라"),
       B(4, "뭐라고 켜 봐 시계는 프로그램이야", nitems=5),                   # 되묻는 말 + 일부 되풀이
       P(10, "빨간 사과 먹자"), B(11, "사과 먹자", nitems=2),                 # 줄여 되풀이
       P(20, "큰 공 굴려"), B(21, "아", nwords=0), P(22, "응"), B(23, "아", nwords=0), P(24, "그래"),
       B(25, "아", nwords=0), B(26, "공 굴려", nitems=2),                     # 사이에 다섯 말: 아직 따라 한 말
       P(30, "사과 줄까?"), B(31, "사과 줘", nitems=2)]                       # '줘'는 새로 이은 말
ev8 = [P(1, "큰 공 굴려"), B(2, "아", nwords=0), P(3, "응"), B(4, "아", nwords=0), P(5, "그래"), B(6, "아", nwords=0),
       P(7, "응"), B(8, "공 굴려", nitems=2)]                                 # 사이에 여섯 말: 스스로 한 말로 셈
f7, f8 = tm.firsts(ev7)["두 낱말"], tm.firsts(ev8)["두 낱말"]
i1 = tm.is_imitation(B(2, "응 사과", nitems=2), ["사과 줄까?"])             # 대답 '응' + 낱말: 더한 말이 있음
c7 = tm.is_combination(B(2, "시계 exe 켜 봐", nitems=4), ["시계.exe 켜 봐"])  # 이름 속 '.'만 다름: 전에 들은 말 그대로
check("따라 한 말은 두 낱말 아님: '뭐라고 켜 봐 시계는 프로그램이야'·'사과 먹자'(← '빨간 사과 먹자')·사이 다섯 말 안 — "
      "'사과 줘'(31)부터, 사이 여섯 말이면 스스로 한 말(8), '응 사과'는 따라 한 말 아님, '시계 exe 켜 봐'(← '시계.exe 켜 봐')도 "
      "들은 말 그대로", f7 == 31 and f8 == 8 and not i1 and not c7, f"{f7} {f8} {i1} {c7}")
# 대화에서도 따라 한 말은 보탠 말이 아님(진행기록 129): '면허?'(← '면허 검색해 봐')·들은 말 그대로 — 새 말은 하나뿐
ev9 = [P(1, "면허 검색해 봐"), B(1, "면허?"), P(2, "면허 검색해 봐"), B(2, "면허?"), P(3, "면허 찾아봐"),
       B(3, "면허 검색해 봐"), B(3.1, "사전 켜 봐", nwords=1), P(3.2, "응?"), P(4, "면허?")]
ev10 = [P(1, "면허 검색해 봐"), B(1, "면허 어디 있어", nwords=1), P(2, "검색 칸에 쳐 봐"), B(2, "면허 쳤어", nwords=1)]
f9, f10 = tm.firsts(ev9)["두 번 이상 주고받기"], tm.firsts(ev10)["두 번 이상 주고받기"]
check("대화에서 따라 한 말('면허?' ← '면허 검색해 봐')은 보탠 말 아님 — 새 말을 둘 보태야 대화", f9 is None and f10 == 2,
      f"{f9} {f10}")
conv = [P(1, "이건 시계야", bases=["시계"]), B(2, "시계?"), P(3, "시간을 나타내는 기계.", bases=["시간", "기계"]),
        B(4, "시계 켜 봐")]
same = [B(1, "문의?"), P(2, "궁금한 것을 물어서 의논함.", bases=["의논"]), B(3, "문의?"), P(4, "궁금한 것을 물어서 의논함.")]
huh = [B(1, "사전 찾았네"), P(2, "응?"), B(3, "사전 찾았네"), P(4, "응?")]
short = [P(1, "이건 시계야", bases=["시계"]), B(2, "시계?")]
echo = [P(1, "시계 켜 봐", bases=["시계"]), B(2, "시계 켜 봐"), P(3, "그래, 시계", bases=["시계"]), B(4, "그래 시계")]
asks = [P(1, "시계 검색해 봐", bases=["시계", "검색"]), B(2, "검색?"), P(3, "처음 화면으로 가 봐", bases=["처음", "화면"]),
        B(4, "처음?")]                                                  # 물음만 잇달아(1~2살 '여러 번 묻기')
v = [tm.is_conversation(x) for x in (conv, same, huh, short, echo, asks)]
check("두 번 이상 주고받기(대화): 같은 이야기에 새 말 보탬 — 같은 말 되풀이·'응?'만 오감·한 번만 주고받음·사람 말 그대로 "
      "따라 하기·물음만 잇달아는 아님", v == [True, False, False, False, False, False], str(v))

# 4) 같이 본 것 이름
ev4 = [B(1, "배"), P(5, "배네", "label", word="배"), B(6, "배"),        # 전에 쓰던 말: 안 셈
       P(10, "사과네", "label", word="사과"), B(12, "사과를 줘"),         # 처음 써 봄(조사 붙어도)
       P(20, "책 있다", "label", word="책"), B(22, "책상"),               # '책상'은 '책'이 아님
       P(30, "물이네", "label", word="물"), B(32, "물야", bases=["물"])]   # 사전 낱말로 봄
labels, used = tm.name_learning(ev4)
check("이름 들은 뒤 처음 써 봄(전에 쓰던 말·다른 낱말은 안 셈)", sorted(labels) == ["물", "배", "사과", "책"]
      and used == {"사과": 12, "물": 32}, f"들음 {sorted(labels)} 써 봄 {used}")

# 5) 혼잣말·부탁
ev5 = [B(1, "사과 눌러 봐", "private_aloud"), B(2, "사과 눌러 봐", "private_inner"), P(3, "이거 열어 봐"),
       {"tick": 3, "who": "person", "kind": "request", "intent": "request", "level": 1},
       {"tick": 6, "who": "person", "kind": "request_end", "intent": "request", "level": 1, "good": True},
       {"tick": 9, "who": "person", "kind": "request_end", "intent": "request", "level": 2, "good": False}]
m5 = tm.measures(ev5)
check("혼잣말은 차례가 아님·부탁", m5["말"] == 1 and m5["주고받기"] == 0 and m5["혼잣말(소리)"] == 1
      and m5["혼잣말(속으로)"] == 1 and (m5["부탁 끝남"], m5["부탁 해냄"]) == (2, 1),
      f"말 {m5['말']} 혼잣말 {m5['혼잣말(소리)']}/{m5['혼잣말(속으로)']} 부탁 {m5['부탁 해냄']}/{m5['부탁 끝남']}")

# 6) 처음 생긴 걸음·절반
ev6 = [B(1, "아", nwords=0), P(2, "응"),                                           # 주고받기(2) — '아'는 사전 낱말 아님
       {"tick": 5, "who": "person", "kind": "request_end", "level": 1, "good": True},  # 가리킨 것 해냄(5)
       P(8, "공이네", "label", word="공"), B(9, "공", nwords=1),                     # 이름 써 봄·첫 낱말(9)
       B(15, "공 줘", nwords=2), B(20, "공?", nwords=1), B(25, "공 어디", nwords=1),   # 두 낱말(15)·묻기(20)·어디(25)
       P(30, "공 어디 갔지?", bases=["공"]), B(31, "공 없어", nwords=1), P(32, "공은 상자에 있어", bases=["공", "상자"]),
       B(33, "상자 열어", nwords=1)]                                               # 대화: 이야기에 새 말 보탬(33)
f = tm.firsts(ev6)
want = {"주고받기": 2, "가리킨 것 해냄": 5, "같이 본 것 이름 써 봄": 9, "첫 낱말": 9, "두 낱말": 15, "묻기": 20,
        "누가·뭐·어디·왜 묻기": 25, "두 번 이상 주고받기": 33}
check("처음 생긴 걸음", f == want, str(f))
r = tm.report(ev6, 34)
check("앞 절반·뒤 절반으로 나눔", r["앞 절반"]["말"] == 5 and r["뒤 절반"]["말"] == 6, f"{r['앞 절반']['말']} {r['뒤 절반']['말']}")
bad = dict(want, **{"두 낱말": 3})                                     # 두 낱말이 가리킨 것 해냄·첫 낱말보다 먼저
oc = tm.order_check(bad)
same_stage = dict(want, **{"두 번 이상 주고받기": 20})                  # 대화가 누가·뭐·어디·왜보다 먼저 — 같은 단계
check("사람 순서와 견줌(같은 단계 안의 앞뒤는 괜찮음)", tm.order_check(want) == [] and ("두 낱말", "가리킨 것 해냄") in oc
      and ("두 낱말", "첫 낱말") in oc and tm.order_check(same_stage) == [] and r["사람 순서와 어긋남"] == [], str(oc))

# 7) 시뮬에서 실제로 모임
p = subprocess.run([sys.executable, "-B", "measure_turns.py", "3", "300", "."], text=True, encoding="utf-8",
                   errors="replace", stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=900,
                   env=dict(os.environ, MEASURE_EVENTS="events_out.json"))
line = [l for l in p.stdout.splitlines() if l.startswith("{")]
got = json.loads(line[-1]) if line else {}
evs = json.loads(open("events_out.json", encoding="utf-8").read()) if os.path.exists("events_out.json") else []
both = (got.get("앞 절반") or {}).get("말", 0) + (got.get("뒤 절반") or {}).get("말", 0)
kinds = {(e["who"], e["kind"]) for e in evs}
check("시뮬 300걸음: 말이 모이고 셈이 나옴", p.returncode == 0 and both > 0 and ("person", "utter") in kinds
      and all(k in got for k in ("앞 절반", "뒤 절반", "처음 생긴 걸음")),
      f"exit {p.returncode} 말 {both} 종류 {sorted(kinds)[:8]} {p.stdout[-300:] if p.returncode else ''}")
check("시뮬: 아기 말엔 사전 낱말이 붙음", all("bases" in e for e in evs if e["who"] == "baby" and e["kind"] in ("say", "ask")))
print(f"{ok}/{ok} 통과")
