"""인터넷 전체 읽기 — 위키백과만이 아니라 어느 사이트든 링크를 따라 사람처럼 돌아다니며 읽는다.

  - 아무 사이트의 페이지를 열어 글과 링크를 읽고, 링크를 따라 다른 사이트로 넘어간다.
  - 사이트마다 robots.txt를 먼저 보고, 막아 둔 곳은 들어가지 않는다(Crawl-delay도 지킨다).
  - 같은 사이트에는 간격을 두고 들어간다(기본 1초). 자기가 누구인지 정직하게 밝힌다(User-Agent).
  - 보기만 한다: GET만 쓰고, 폼 보내기·로그인은 하지 않는다. 글(html·text)만 읽고 큰 파일은 안 받는다.
  - 찾기: 지금까지 읽은 페이지에서 찾고, 설정한 찾기 방법이 있으면 그것도 쓴다.
컴퓨터 세상(computer_world.ComputerWorld)이 쓰는 '내용 통로'와 같은 모양(RealSource와 같은 함수들)이다.
여기(개발 환경)에서는 가짜 응답으로만 시험한다(인터넷 접속 안 함).
"""
import html
import re
import time
import urllib.parse
import urllib.robotparser
from html.parser import HTMLParser

from computer_world import split_words, MAX_RESULTS

USER_AGENT = "AGI-baby/1.0 (personal learning program; reads public pages, respects robots.txt)"
MIN_INTERVAL = 1.0            # 같은 사이트에 들어가는 최소 간격(초)
MAX_BYTES = 2_000_000
TEXT_LIMIT = 4000             # 한 페이지에서 읽어 두는 글자 수
TEXT_TYPES = ("text/html", "text/plain", "application/xhtml")


class _Reader(HTMLParser):
    """HTML에서 제목·본문 글·링크(글자, 주소)를 뽑는다. 스크립트·스타일은 읽지 않는다."""
    SKIP = {"script", "style", "noscript", "template", "svg", "head"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.texts, self.links = "", [], []
        self._skip = 0
        self._in_title = False
        self._a = None

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self._in_title = True
        if tag in self.SKIP and tag != "head":
            self._skip += 1
        if tag == "a":
            href = dict(attrs).get("href")
            self._a = [href, []]

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
        if tag in self.SKIP and tag != "head" and self._skip:
            self._skip -= 1
        if tag == "a" and self._a is not None:
            href, parts = self._a
            text = " ".join(" ".join(parts).split())
            if href and text:
                self.links.append((text, href))
            self._a = None

    def handle_data(self, data):
        if self._in_title:
            self.title += data
            return
        if self._skip:
            return
        if self._a is not None:
            self._a[1].append(data)
        s = data.strip()
        if s:
            self.texts.append(s)


def _urllib_fetch(url, timeout=20):
    """GET 한 번: (상태, 내용 종류, 바이트). 사용자 PC에서만 쓴다."""
    import urllib.error
    import urllib.request
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html,text/plain;q=0.9"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            ctype = r.headers.get("Content-Type", "")
            return r.status, ctype, r.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", "") if e.headers else "", b""


def _decode(body, ctype):
    m = re.search(r"charset=([\w-]+)", ctype or "", re.I)
    for enc in ([m.group(1)] if m else []) + ["utf-8", "cp949", "latin-1"]:
        try:
            return body.decode(enc)
        except (LookupError, UnicodeDecodeError):
            continue
    return body.decode("utf-8", errors="replace")


class WebSource:
    """어느 사이트든 읽는 통로. fetch(url) -> (상태, 내용 종류, 바이트) 를 바꿔 낄 수 있다."""
    kind = "internet"

    def __init__(self, start_urls=(), fetch=None, search=None, now=time.time, sleep=time.sleep,
                 min_interval=MIN_INTERVAL):
        self.fetch = fetch or _urllib_fetch
        self._search = search                 # search(query) -> [(제목, 주소)] (없으면 읽은 것에서만)
        self.now, self.sleep = now, sleep
        self.min_interval = min_interval
        self.urls = {}                        # 보이는 이름(링크 글자·제목) -> 주소
        self._cache = {}                      # 주소 -> 페이지
        self._robots = {}                     # 사이트 -> RobotFileParser 또는 None(못 읽음 = 허용)
        self._last = {}                       # 사이트 -> 마지막 요청 시각
        self.vocab = set()
        self.last_error = None
        self.visited = []                     # 읽은 주소(순서대로)
        self.refused = []                     # robots.txt 때문에 안 들어간 주소
        self._links_of = {}                   # 페이지 주소 -> {링크 글자: 주소} (그 페이지 안에서의 뜻)
        self.seed_titles = []
        for u in start_urls:
            name = self._name_for_url(u)
            self.urls.setdefault(name, u)
            self.seed_titles.append(name)

    # ── 이름과 주소 ──
    @staticmethod
    def _name_for_url(url):
        p = urllib.parse.urlparse(url)
        tail = urllib.parse.unquote(p.path.rstrip("/").rsplit("/", 1)[-1]) if p.path.strip("/") else ""
        return (tail.replace("_", " ") or p.netloc) or url

    def _site(self, url):
        p = urllib.parse.urlparse(url)
        return f"{p.scheme}://{p.netloc}"

    # ── 예의: robots.txt와 간격 ──
    def _wait_turn(self, site, delay=None):
        gap = max(self.min_interval, delay or 0)
        last = self._last.get(site)
        if last is not None:
            w = gap - (self.now() - last)
            if w > 0:
                self.sleep(w)
        self._last[site] = self.now()

    def allowed(self, url):
        site = self._site(url)
        if site not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                self._wait_turn(site)
                status, ctype, body = self.fetch(site + "/robots.txt")
                if status == 200:
                    rp.parse(_decode(body, ctype).splitlines())
                    self._robots[site] = rp
                elif status in (401, 403):
                    rp.disallow_all = True       # 목록 자체를 막아 두면 들어가지 않는다
                    self._robots[site] = rp
                else:
                    self._robots[site] = None    # 없으면 막은 게 없다
            except Exception:
                self._robots[site] = None
        rp = self._robots[site]
        return True if rp is None else rp.can_fetch(USER_AGENT, url)

    def _delay(self, url):
        rp = self._robots.get(self._site(url))
        try:
            return rp.crawl_delay(USER_AGENT) if rp is not None else None
        except Exception:
            return None

    # ── 페이지 ──
    def _get_url(self, url, title):
        if url in self._cache:
            return self._cache[url]
        p = urllib.parse.urlparse(url)
        if p.scheme not in ("http", "https"):
            self.last_error = "http/https가 아님"
            return None
        if not self.allowed(url):
            self.refused.append(url)
            self.last_error = "robots.txt가 막아 둔 곳"
            self._cache[url] = None
            return None
        self._wait_turn(self._site(url), self._delay(url))
        try:
            status, ctype, body = self.fetch(url)
        except Exception as e:
            self.last_error = f"{type(e).__name__}: {e}"
            return None
        if status != 200 or not body:
            self.last_error = f"응답 {status}"
            self._cache[url] = None
            return None
        if ctype and not any(t in ctype.lower() for t in TEXT_TYPES):
            self.last_error = f"글이 아닌 내용({ctype})"
            self._cache[url] = None
            return None
        if len(body) > MAX_BYTES:
            self.last_error = "너무 큼"
            self._cache[url] = None
            return None
        raw = _decode(body, ctype)
        if "html" in (ctype or "html").lower():
            r = _Reader()
            try:
                r.feed(raw)
            except Exception:
                pass
            text = html.unescape(" ".join(r.texts))
            page_title = " ".join(r.title.split())
            links = []
            for label, href in r.links:
                full = urllib.parse.urljoin(url, href).split("#", 1)[0]
                if urllib.parse.urlparse(full).scheme in ("http", "https") and len(label) <= 60:
                    links.append((label, full))
        else:
            text, page_title, links = raw, "", []
        text = " ".join(text.split())[:TEXT_LIMIT]
        names = []
        here = {}
        for label, full in links:
            if label not in self.urls:
                self.urls[label] = full
            here.setdefault(label, full)
            if label not in names and label != title:
                names.append(label)
        self._links_of[url] = here
        self.vocab.update(names)
        self.vocab.add(title)
        self.visited.append(url)
        self.last_error = None
        page = {"title": title, "words": [title] + split_words(text) + names[:12], "links": set(names),
                "text": text, "source": url, "page_title": page_title}
        self._cache[url] = page
        return page

    def page(self, title):
        url = self.urls.get(title) or (title if str(title).startswith(("http://", "https://")) else None)
        if url is None:
            return None
        return self._get_url(url, title)

    def page_from(self, title, from_url):
        """지금 보는 페이지(from_url)의 링크를 따라간다. 그 페이지에 없는 이름이면 보통 page()."""
        url = self._links_of.get(from_url, {}).get(title)
        if url is None:
            return self.page(title)
        return self._get_url(url, title)

    def titles(self):
        seen = [t for t, u in self.urls.items() if self._cache.get(u)]
        return sorted(set(seen) | set(self.seed_titles))

    def search(self, query):
        """찾기: 설정한 찾기 방법(있으면) + 지금까지 읽은 페이지 중 그 말이 든 것."""
        found = []
        if self._search is not None:
            try:
                for t, u in (self._search(query) or [])[:MAX_RESULTS]:
                    self.urls.setdefault(t, u)
                    found.append(t)
                self.last_error = None
            except Exception as e:
                self.last_error = f"{type(e).__name__}: {e}"
        for name, url in self.urls.items():
            pg = self._cache.get(url)
            if pg and (query in name or query in pg["text"]) and name not in found:
                found.append(name)
        if query in self.urls and query not in found:
            found.insert(0, query)
        self.vocab.update(found)
        return found[:MAX_RESULTS]


def wiki_search(lang="ko"):
    """찾기 방법(기본): 위키백과 공개 검색(opensearch API) — 찾은 제목을 그 주소와 함께 준다.
    검색엔진 결과 페이지는 대부분 robots.txt가 막아 두어서 기본으로는 쓰지 않는다."""
    def search(query):
        import crawler
        out = []
        for t in crawler.search(query, lang, MAX_RESULTS):
            out.append((t, f"https://{lang}.wikipedia.org/wiki/" + urllib.parse.quote(t.replace(" ", "_"))))
        return out
    return search


def browser_engine_search():
    """찾기 방법(선택): browser_search.py로 여러 검색엔진을 브라우저로 연다(config.WEB_SEARCH = "browser")."""
    def search(query):
        import browser_search
        return [(r["title"], r["url"]) for r in (browser_search.search(query, MAX_RESULTS) or [])
                if r.get("title") and r.get("url")]
    return search


def default_search():
    try:
        import config
        how = getattr(config, "WEB_SEARCH", "wiki")
    except Exception:
        how = "wiki"
    if how == "browser":
        return browser_engine_search()
    if how in ("", None, "none"):
        return None
    return wiki_search()


def default_start_urls():
    try:
        import config
        u = list(getattr(config, "WEB_START_URLS", []) or [])
        if u:
            return u
    except Exception:
        pass
    return ["https://ko.wikipedia.org/wiki/%EC%9C%84%ED%82%A4%EB%B0%B1%EA%B3%BC:%EB%8C%80%EB%AC%B8"]
