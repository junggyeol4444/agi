"""부모 자리 시험 — 다시 짜기 ②(2026-12-09). 사용자가 정함: 집의 부모는 사용자가 해도 되고, 사용자가 없는 동안은
사용자 PC의 올라마(Ollama)가 한다. 올라마가 없으면 사용자가 부모. 아기 안에는 LLM을 넣지 않는다(부모 자리에만).
개발 환경은 인터넷 금지 — 올라마는 가짜 응답(transport)으로만 시험한다.

  1. 올라마 연결: 이 PC 밖 주소는 거절. /api/tags에서 대화 모델을 고름(글→숫자 모델은 빼고, 설정한 이름이 있으면 그것,
     안 깔렸으면 못 씀). /api/chat에 stream 끔·지시문·아기가 보는 화면을 보냄. 대답 다듬기(생각 블록·이름표·기호 빼기,
     두 문장까지, 한글 없으면 버림)와 되묻는 말 알아보기.
  2. 화면 설명: 바탕화면 아이콘·사전 뜻풀이 글·아기 눈이 간 곳이 부모에게 가는 말에 들어감.
  3. 부모 자리: 사용자가 최근에 했으면 사용자, 아니면 닿는 올라마, 아니면 비어 있음. 시간이 지나면 올라마로 넘어감.
     올라마는 한동안 조용하고 아기가 새것을 보면 먼저 말을 건넴(같은 것엔 또 안 함).
  4. 아기와 함께(가짜 올라마): 집이 부모 자리로 만들어지고, 아기가 물으면 올라마가 바로 대답해 물음이 닫히고 '올라마에게
     들은 것'으로 남음. 올라마가 한 말은 아기가 올라마에게 들은 것으로 남김. 올라마에 묻는 동안 아기 잠금이 풀려 있음
     (사이트·채팅이 안 멈춤). 사이트 보기에 부모 자리와 집 화면(아이콘 전부)이 보임.
  5. 사용자가 사이트에서 하면(note_user_here) 그동안 올라마는 안 불림. 올라마가 고장 나면 헛돌지 않고 '비어 있음'이 되고,
     아기 물음은 사이트에 남아 사용자를 기다림.
"""
import threading

import computer_world as cw
import parent


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


class Clock:
    def __init__(self, t=1000.0):
        self.t = t

    def __call__(self):
        return self.t


class FakeOllama:
    """가짜 올라마(인터넷·진짜 올라마 없이). 받은 요청을 적어 두고, 정해 둔 대답을 준다."""

    def __init__(self, models=("nomic-embed-text:latest", "gemma3:4b"), reply="이건 사전이야.", answer="그건 과일이야."):
        self.models, self.reply, self.answer = list(models), reply, answer
        self.calls = []
        self.broken = False
        self.on_chat = None

    def __call__(self, method, path, body, timeout):
        self.calls.append((method, path, body))
        if self.broken:
            raise parent.OllamaError("ConnectionRefusedError: 연결 거부")
        if path == "/api/tags":
            return {"models": [{"name": n, "model": n} for n in self.models]}
        if self.on_chat:
            self.on_chat()
        last = body["messages"][-1]["content"]
        text = self.answer if "[아기가 물은 말]" in last else self.reply
        return {"model": body["model"], "message": {"role": "assistant", "content": text}, "done": True}


def part1():
    out = []
    try:
        parent.OllamaClient(url="http://example.com:11434", transport=FakeOllama())
        refused = False
    except ValueError:
        refused = True
    fake = FakeOllama()
    c = parent.OllamaClient(url="http://localhost:11434", transport=fake)
    p = parent.OllamaParent(c, source=None, clock=Clock())
    p.check()
    p2 = parent.OllamaParent(parent.OllamaClient(transport=FakeOllama(models=("gemma3:4b", "llama3.2:latest"))),
                             model="llama3.2", clock=Clock())
    p2.check()
    p3 = parent.OllamaParent(parent.OllamaClient(transport=FakeOllama()), model="qwen3", clock=Clock())
    p3.check()
    out.append(check(f"올라마 연결: 밖 주소 거절({refused}), 글→숫자 모델 빼고 '{p.model}', 설정한 이름 → '{p2.model}', "
                     f"안 깔린 이름 → 못 씀({p3.ok}, {p3.error})",
                     refused and p.model == "gemma3:4b" and p.ok and p2.model == "llama3.2:latest"
                     and p3.ok is False and "안 깔려" in (p3.error or "")))
    scr = cw.Screen("page", "사과", ["사과", "사과나무의", "열매"], {"열매"}, source="dict", text="사과나무의 열매.")
    p.hear("사과?")
    p.maybe_talk(scr)
    said = p.think()
    body = fake.calls[-1][2]
    msgs = body["messages"]
    out.append(check(f"/api/chat: stream 끔({body['stream']}), 모델 {body['model']}, 지시문에 부모 역할, 화면·아기 말이 같이 감 → '{said}'",
                     body["stream"] is False and body["model"] == "gemma3:4b" and msgs[0]["role"] == "system"
                     and "부모" in msgs[0]["content"] and "[아기가 보는 화면]" in msgs[-1]["content"]
                     and "사과?" in msgs[-1]["content"] and said == "이건 사전이야."
                     and p.maybe_talk(scr) == {"type": "utter", "text": "이건 사전이야."}))
    c1 = parent.clean("<think>음…</think>부모: 그건 사과야! 😊 정말 맛있지. 또 먹을래?")
    c2 = parent.clean("Hello there!")
    c3 = parent.clean("“사전” 프로그램 (사전.exe)을 눌러 봐")
    out.append(check(f"대답 다듬기: '{c1}', 영어만 → {c2}, 기호 빼기 '{c3}', 되묻기 알아봄",
                     c1 == "그건 사과야! 정말 맛있지." and c2 is None and c3 == "사전 프로그램 사전.exe 을 눌러 봐"
                     and parent.is_clarify("뭐라고?") and parent.is_clarify("응?") and not parent.is_clarify("사과야")))
    return out


def part2():
    home = cw.Screen("home", "바탕화면", ["내파일", "사전.exe", "메모장.exe"], {"내파일", "사전.exe", "메모장.exe"})
    page = cw.Screen("page", "사과", ["사과", "사과나무의", "열매"], {"열매"}, source="dict", text="사과나무의 열매.")
    d1, d2 = parent.describe(home), parent.describe(page)
    return [check(f"화면 설명: '{d1}' / '{d2}'",
                  d1.startswith("바탕화면") and "사전.exe" in d1 and "메모장.exe" in d1 and "아기 눈이 간 곳" in d1
                  and d2.startswith("사전 뜻풀이 '사과'") and "글: 사과나무의 열매." in d2)]


def part3():
    out = []
    clock = Clock()
    fake = FakeOllama()
    o = parent.OllamaParent(parent.OllamaClient(transport=fake), clock=clock, talk_gap=3)
    user = cw.RealPerson()
    seat = parent.ParentSeat(user, o, fresh=600, clock=clock)
    home = cw.Screen("home", "바탕화면", ["내파일", "사전.exe"], {"내파일", "사전.exe"})
    seat.maybe_talk(home)
    first = seat.kind
    wants = seat.wants_to_think()
    seat.think()                             # 처음 한 번 알아봄(닿나)
    seat.maybe_talk(home)
    after_check = seat.kind
    seat.note_user()
    seat.maybe_talk(home)
    with_user = seat.kind
    clock.t += 601
    seat.maybe_talk(home)
    later = seat.kind
    out.append(check(f"부모 자리: 처음 '{first}'(알아보기 전, 알아볼 차례 {wants}) → 올라마가 닿으면 '{after_check}' → "
                     f"사용자가 하면 '{with_user}' → 10분 지나면 '{later}'",
                     first == "human" and wants and after_check == "ollama" and with_user == "human" and later == "ollama"))
    # 먼저 말 건네기: 조용히 talk_gap걸음 → 생각 → 다음 걸음에 말. 같은 화면엔 또 안 함, 새 화면이면 또
    for _ in range(3):
        seat.maybe_talk(home)
    w1 = seat.wants_to_think()
    seat.think()
    ev = seat.maybe_talk(home)
    for _ in range(5):
        seat.maybe_talk(home)
    w2 = seat.wants_to_think()
    page = cw.Screen("page", "사과", ["사과", "열매"], {"열매"}, source="dict", text="사과나무의 열매.")
    for _ in range(3):
        seat.maybe_talk(page)
    w3 = seat.wants_to_think()
    out.append(check(f"먼저 말 건네기: 조용하면 생각({w1}) → '{(ev or {}).get('text')}', 같은 화면엔 또 안 함({w2}), "
                     f"새 화면이면 또({w3})",
                     w1 and ev == {"type": "utter", "text": "이건 사전이야."} and not w2 and w3))
    v = seat.view()
    out.append(check(f"사이트에 보일 것: 지금 '{v['지금']}', 모델 {v['모델']}, 올라마 {v['올라마']}, 주고받은 말 {len(v['주고받은 말'])}",
                     v["지금"] == "올라마" and v["모델"] == "gemma3:4b" and v["올라마"] == "닿음"
                     and any(r["who"] == "올라마" for r in v["주고받은 말"])))
    # 올라마가 없으면(안 닿으면) 비어 있음
    clock2 = Clock()
    dead = FakeOllama()
    dead.broken = True
    seat2 = parent.ParentSeat(cw.RealPerson(), parent.OllamaParent(parent.OllamaClient(transport=dead), clock=clock2),
                              clock=clock2)
    seat2.think()
    seat2.maybe_talk(home)
    v2 = seat2.view()
    w_now = seat2.wants_to_think()
    clock2.t += parent.CHECK_EVERY
    w_later = seat2.wants_to_think()
    out.append(check(f"올라마가 안 닿음: 지금 '{v2['지금']}'({v2['올라마']}), 바로 또 알아보지 않음({w_now}), "
                     f"{parent.CHECK_EVERY}초 뒤 다시 알아봄({w_later})",
                     v2["지금"] == "비어 있음" and "안 닿음" in v2["올라마"] and not w_now and w_later))
    return out


def part4_5():
    import baby
    out = []
    fake = FakeOllama()
    orig = parent.OllamaClient.__init__

    def init(self, url=None, transport=None, timeout=None):
        orig(self, url, transport or fake, timeout)

    parent.OllamaClient.__init__ = init
    baby.PARENT_SEAT = True
    try:
        b = baby.reset_baby()
        env = b._active_world()
        seat = env.person
        clock = Clock()
        seat.clock = clock
        seat.ollama.clock = clock
        # 올라마에 묻는 동안 아기 잠금이 풀려 있나(다른 줄기에서 잡아 봄)
        free = []

        def try_lock():
            got = []

            def grab():                      # 잡아 본 줄기에서 바로 놓는다(잠금은 잡은 줄기만 놓을 수 있음)
                ok = b.lock.acquire(timeout=2)
                got.append(ok)
                if ok:
                    b.lock.release()

            t = threading.Thread(target=grab)
            t.start()
            t.join()
            free.append(bool(got and got[0]))

        fake.on_chat = try_lock
        b.live(160)
        asked = [(w, r) for w, recs in b.heard_answers.items() for r in recs
                 if r.get("from") == "ollama" and r.get("asked")]
        heard = [(w, r) for w, recs in b.heard_answers.items() for r in recs
                 if r.get("from") == "ollama" and not r.get("asked")]
        chats = [c for c in fake.calls if c[1] == "/api/chat"]
        out.append(check(f"아기와 함께: 집의 부모 자리 {type(seat).__name__}·지금 '{seat.kind}', 올라마에 물은 수 {len(chats)}, "
                         f"아기가 물어 올라마에게 들은 것 {len(asked)}, 올라마 말을 들은 것 {len(heard)}, "
                         f"남은 물음 {len(getattr(b, 'open_questions', {}) or {})}",
                         isinstance(seat, parent.ParentSeat) and seat.kind == "ollama" and chats and asked
                         and not (getattr(b, "open_questions", None) or {})))
        log = [line for line in b.computer_log if "올라마에게 들음" in line]
        out.append(check(f"아기 기록에 '올라마에게 들음' {len(log)}줄(예: {log[-1][:50] if log else None})", bool(log)))
        out.append(check(f"올라마에 묻는 동안 아기 잠금이 풀려 있음: {sum(free)}/{len(free)}번",
                         free and all(free)))
        v = b.site_view()
        p, s = v.get("parent") or {}, (v.get("now") or {}).get("화면") or {}
        out.append(check(f"사이트 보기: 부모 자리 '{p.get('지금')}'·모델 {p.get('모델')}·주고받은 말 {len(p.get('주고받은 말') or [])}, "
                         f"화면 '{s.get('kind')}' 이름들 {len(s.get('names') or [])}개·눈이 간 곳 {s.get('seen')}",
                         p.get("지금") == "올라마" and p.get("모델") == "gemma3:4b" and p.get("주고받은 말")
                         and "seen" in s and "names" in s))
        # 5) 사용자가 하면 그동안 올라마는 안 불림
        fake.on_chat = None
        n0 = len([c for c in fake.calls if c[1] == "/api/chat"])
        b.note_user_here()
        seat.user_at = clock.t
        b.live(60)
        n1 = len([c for c in fake.calls if c[1] == "/api/chat"])
        out.append(check(f"사용자가 있으면 올라마 안 부름: {n1 - n0}번, 지금 '{seat.kind}', 사이트 '{b.site_view()['parent']['지금']}'",
                         n1 == n0 and seat.kind == "human" and b.site_view()["parent"]["지금"] == "사용자"))
        # 올라마가 고장: 헛돌지 않고 비어 있음, 물음은 사용자를 기다림
        clock.t += 601
        fake.broken = True
        b.live(120)
        v = b.site_view()["parent"]
        waiting = getattr(b, "open_questions", None) or {}
        out.append(check(f"올라마 고장: live가 끝남, 지금 '{v['지금']}'({v['올라마']}), 사용자를 기다리는 물음 {len(waiting)}",
                         v["지금"] == "비어 있음" and v["올라마"] != "닿음" and len(waiting) >= 1))
    finally:
        parent.OllamaClient.__init__ = orig
        baby.PARENT_SEAT = False
    return out


def main():
    results = part1() + part2() + part3() + part4_5()
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
