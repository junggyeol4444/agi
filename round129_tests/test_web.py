"""인터넷 전체 읽기(web_source.py) 시험 — 가짜 응답만 쓴다(인터넷 접속 안 함).

확인하는 것:
  1. robots.txt가 막은 곳은 들어가지 않는다(refused, 에러 화면).
  2. 같은 사이트는 간격을 두고, Crawl-delay가 있으면 그만큼 기다린다.
  3. 링크를 따라 다른 사이트로 넘어간다(ComputerWorld의 follow로).
  4. 스크립트·스타일 글은 읽지 않는다.
  5. 글이 아닌 내용(그림 등)은 읽지 않는다.
  6. 찾기: 읽은 페이지에서 그 말이 든 것을 찾는다.
  7. 같은 글자의 링크가 사이트마다 다른 곳을 가리킬 때, 지금 페이지의 링크를 따라간다.
  8. 보내는 요청은 GET 주소뿐이고 User-Agent는 정직하다(모듈 값 확인).
"""
import computer_world as cw
import web_source as ws

PAGES = {
    "https://a.example/robots.txt": (200, "text/plain", b"User-agent: *\nDisallow: /private\n"),
    "https://a.example/start": (200, "text/html; charset=utf-8", """
        <html><head><title>시작 페이지</title><script>var x = "숨은말";</script></head>
        <body><style>.y{color:red}</style>
        <p>고래는 바다에 사는 포유류이다.</p>
        <a href="/private/secret">비밀</a>
        <a href="https://b.example/whale">고래 이야기</a>
        <a href="/pic.png">그림</a>
        <a href="/next">다음</a>
        </body></html>""".encode("utf-8")),
    "https://a.example/private/secret": (200, "text/html", b"<p>should never be read</p>"),
    "https://a.example/pic.png": (200, "image/png", b"\x89PNG...."),
    "https://a.example/next": (200, "text/html", "<p>a 사이트의 다음 쪽</p>".encode("utf-8")),
    "https://b.example/robots.txt": (200, "text/plain", b"User-agent: *\nCrawl-delay: 5\n"),
    "https://b.example/whale": (200, "text/html; charset=utf-8", """
        <html><head><title>고래</title></head><body>
        <p>대왕고래는 지구에서 가장 큰 동물이다. 크릴을 먹는다.</p>
        <a href="/krill">크릴</a> <a href="/next2">다음</a>
        </body></html>""".encode("utf-8")),
    "https://b.example/krill": (200, "text/html", "<p>크릴은 작은 갑각류이다.</p>".encode("utf-8")),
    "https://b.example/next2": (200, "text/html", "<p>b 사이트의 다음 쪽</p>".encode("utf-8")),
}

requested = []


def fetch(url):
    requested.append(url)
    return PAGES.get(url, (404, "text/html", b""))


class Clock:
    def __init__(self):
        self.t = 1000.0
        self.slept = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.slept.append(round(s, 3))
        self.t += s


def scroll_to(world, word):
    """사람이 스크롤하듯 그 링크가 보일 때까지 읽어 내려간다."""
    for _ in range(200):
        if word in [world.screen.resolve(w) for w in world.screen.visible()]:
            return True
        world.step("read")
    return word in [world.screen.resolve(w) for w in world.screen.visible()]


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return ok


def main():
    clock = Clock()
    src = ws.WebSource(["https://a.example/start"], fetch=fetch, now=clock.now, sleep=clock.sleep)
    results = []

    # 시작 페이지 읽기
    start_name = src.seed_titles[0]
    pg = src.page(start_name)
    results.append(check("시작 페이지를 읽음", pg is not None and "고래는" in pg["text"]))
    results.append(check("스크립트·스타일 글은 안 읽음", "숨은말" not in pg["text"] and "color" not in pg["text"]))
    results.append(check("페이지 제목", pg["page_title"] == "시작 페이지"))
    results.append(check("링크가 보임", {"비밀", "고래 이야기", "그림", "다음"} <= pg["links"]))

    # robots.txt가 막은 곳
    bad = src.page("비밀")
    results.append(check("robots.txt가 막은 곳은 안 들어감",
                         bad is None and "https://a.example/private/secret" in src.refused
                         and "https://a.example/private/secret" not in requested))

    # 글이 아닌 내용
    results.append(check("그림은 안 읽음", src.page("그림") is None and "글이 아닌" in (src.last_error or "")))

    # 컴퓨터 세상에서 링크 따라 다른 사이트로
    world = cw.ComputerWorld(src, person=None, seed=1)
    world.screen = world._open(start_name)
    scroll_to(world, "고래 이야기")
    world.focus = "고래 이야기"
    world.step("follow")
    results.append(check("링크 따라 다른 사이트로 넘어감",
                         world.screen.kind == "page" and world.screen.source == "https://b.example/whale"))

    # 다른 사이트의 Crawl-delay: b 사이트 두 번째 요청은 5초 기다림
    before = list(clock.slept)
    scroll_to(world, "크릴")
    world.focus = "크릴"
    world.step("follow")
    waited = clock.slept[len(before):]
    results.append(check("Crawl-delay(5초)를 지킴", world.screen.source == "https://b.example/krill"
                         and any(w >= 4.9 for w in waited)))

    # 같은 글자 '다음'이 사이트마다 다른 곳: b 사이트 고래 페이지에서는 b의 다음 쪽
    world.step("back")
    scroll_to(world, "다음")
    world.focus = "다음"
    world.step("follow")
    results.append(check("지금 페이지의 '다음'을 따라감", world.screen.source == "https://b.example/next2"))

    # 같은 사이트 간격(1초): a 사이트를 이어서 두 번 요청하면 기다림
    clock2 = Clock()
    src2 = ws.WebSource(["https://a.example/start"], fetch=fetch, now=clock2.now, sleep=clock2.sleep)
    src2.page(src2.seed_titles[0])
    src2.page("다음")
    results.append(check("같은 사이트는 1초 간격", clock2.slept and all(s <= 1.0 for s in clock2.slept)
                         and sum(clock2.slept) >= 0.99))

    # 찾기: 읽은 페이지 중 그 말이 든 것
    found = src.search("크릴")
    results.append(check("읽은 페이지에서 찾기", "고래 이야기" in found and "크릴" in found))

    # 정직한 이름, GET 주소만
    results.append(check("정직한 User-Agent", "AGI-baby" in ws.USER_AGENT and "robots.txt" in ws.USER_AGENT))
    results.append(check("요청은 http(s) 주소뿐", all(u.startswith(("http://", "https://")) for u in requested)))

    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
