import os as _os
try:
    # 크롬·엣지가 없어서 설치 파일이 크로미움을 따로 받아 둔 폴더가 있을 때만 알려 준다(없으면 컴퓨터에 깔린 브라우저를 씀)
    import config as _cfg
    if _os.path.isdir(_cfg.BROWSER_DIR):
        _os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", _cfg.BROWSER_DIR)
except Exception:
    pass
import json, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import baby

HERE = os.path.dirname(os.path.abspath(__file__))
PORT = 8000

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def end_headers(self):
        # 보안: 다른 사이트가 아기 화면을 몰래 자기 페이지에 넣고 누르게 속이지 못하게(클릭재킹),
        # 받은 내용을 다른 종류로 짐작해서 실행하지 않게
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        super().end_headers()
    def _json(self,obj,code=200):
        body=json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(body))); self.end_headers()
        self.wfile.write(body)
    def _file(self,path,ctype):
        with open(path,"rb") as f: body=f.read()
        self.send_response(200); self.send_header("Content-Type",ctype)
        self.send_header("Content-Length",str(len(body))); self.end_headers()
        self.wfile.write(body)
    # ── 보안: 이 PC의 이 화면에서 온 요청만 받는다 ──
    #  - Host가 localhost/127.0.0.1이 아니면 거절(DNS 리바인딩 막기)
    #  - 다른 웹사이트(Origin)가 보낸 요청은 거절(몰래 보내는 요청 막기)
    #  - POST는 JSON만(다른 사이트가 폼으로 몰래 보내지 못하게)
    def _local_hosts(self):
        return {f"localhost:{PORT}", f"127.0.0.1:{PORT}", f"[::1]:{PORT}"}
    def _request_allowed(self, post):
        hosts = self._local_hosts()
        if self.headers.get("Host", "") not in hosts:
            return False
        origin = self.headers.get("Origin")
        if origin is not None and origin not in {"http://" + h for h in hosts}:
            return False
        if post and not (self.headers.get("Content-Type", "").split(";")[0].strip() == "application/json"):
            return False
        return True
    def _refuse(self):
        self._json({"ok": False, "error": "이 PC의 아기 화면에서 온 요청만 받아요"}, 403)
    def do_GET(self):
        if not self._request_allowed(post=False):
            return self._refuse()
        if self.path in ("/","/index.html"):
            self._file(os.path.join(HERE,"index.html"),"text/html; charset=utf-8")
        elif self.path=="/favicon.ico":
            self.send_response(204); self.end_headers()      # 아이콘 없음(브라우저가 저절로 묻는 것)
        elif self.path.startswith("/browsing"):
            # 아이의 브라우저가 지금 뭘 하는지 (오른쪽 패널 실황)
            try:
                import browser_search
                self._json({"ok":True, **browser_search.now()})
            except Exception as e:
                self._json({"ok":False,"error":str(e)[:100]})
        elif self.path.startswith("/browser_view.png"):
            # 아이가 보고 있는 브라우저 화면(스크린샷 한 장)
            try:
                import browser_search
                p = browser_search.SHOT_PATH
                if os.path.exists(p):
                    body=open(p,"rb").read()
                    self.send_response(200)
                    self.send_header("Content-Type","image/png")
                    self.send_header("Content-Length",str(len(body)))
                    self.send_header("Cache-Control","no-store")
                    self.end_headers(); self.wfile.write(body)
                else:
                    self.send_response(404); self.end_headers()
            except Exception:
                self.send_response(404); self.end_headers()
        else: self._json({"error":"not found"},404)
    def do_POST(self):
        if not self._request_allowed(post=True):
            return self._refuse()
        n=int(self.headers.get("Content-Length",0))
        raw=self.rfile.read(n) if n else b"{}"
        try: data=json.loads(raw.decode("utf-8") or "{}")
        except: data={}
        if self.path=="/live":
            steps=max(1,min(20000,int(data.get("steps",50))))
            ml=int(data.get("mem_len",baby.get_baby().mem_len))
            if ml!=baby.get_baby().mem_len:
                baby.auto.stop(); baby.reset_baby(mem_len=ml)
            evs=baby.get_baby().live(steps)
            s=baby.get_baby().stats(); s["auto"]=baby.auto.status()
            self._json({"ok":True,"events":evs[-60:],"stats":s})
        elif self.path=="/auto":
            if data.get("on"):
                ty = data.get("target_years", None)
                ty = float(ty) if ty not in (None,"","null") else None
                baby.auto.start(rate=int(data.get("rate",200)),
                                min_loops=int(data.get("min_loops",10000)),
                                target_years=ty,
                                curious_auto=data.get("curious_auto", True))
            else:
                baby.auto.stop()
            s=baby.get_baby().stats(); s["auto"]=baby.auto.status()
            self._json({"ok":True,"stats":s})
        elif self.path=="/toggle":
            # 화면 버튼: 자동 다운로드 설정 켜고/끄기
            key=(data.get("key") or "").strip()
            val=bool(data.get("value"))
            ok=baby.set_setting(key, val)
            self._json({"ok":ok,"settings":dict(baby.SETTINGS)})
        elif self.path=="/settings":
            self._json({"ok":True,"settings":dict(baby.SETTINGS)})
        elif self.path=="/view":
            # 한 화면 사이트: 위 줄·지금 하는 것·배운 것·아기가 물어본 것 + 자동 상태·설정
            b=baby.get_baby()
            v=b.site_view()
            self._json({"ok":True, **v, "auto":baby.auto.status(), "settings":dict(baby.SETTINGS)})
        elif self.path=="/feedback":
            # 사람 반응(👍/👎) — 목소리의 좋음/아님처럼 타고난 신호로 받는다
            b=baby.get_baby()
            b.note_user_here()      # 사용자가 곁에 있다 — 그동안 집의 부모 자리는 사용자(parent.py)
            self._json({"ok":True,"learned":b.feedback(bool(data.get("good")), (data.get("text") or "").strip())})
        elif self.path=="/growth":
            self._json({"ok":True,"growth":baby.get_baby().growth_view()})
        elif self.path=="/screen_status":
            self._json({"ok":True,"screen":baby.get_baby().screen_status()})
        elif self.path=="/outside_places":
            # 혼자 가도 되는 곳(사이트 주소나 프로그램 이름)을 하나 넣거나 뺀다 — 처음엔 없음(⑦, 2026-12-14)
            b=baby.get_baby()
            place=(data.get("place") or "").strip()
            if place:
                v=b.set_outside_place(place, add=not data.get("remove"))
            else:
                v=b.outside_view()
            self._json({"ok":True,"outside":v})
        elif self.path=="/screen_permission":
            self._json({"ok":True,**baby.get_baby().answer_screen_permission(bool(data.get("yes")))})
        elif self.path=="/answer":
            # 아기가 물어본 것에 사람이 대답(또는 '못 알아듣겠어')
            baby.get_baby().note_user_here()
            self._json({"ok":True,**baby.get_baby().answer_question((data.get("word") or "").strip(),
                        data.get("text") or "", bool(data.get("understood", True)))})
        elif self.path=="/meaning":
            b=baby.get_baby()
            self._json({"ok":True,"meaning":b.meaning_of((data.get("word") or "").strip())})
        elif self.path=="/chat":
            # 채팅: 아는 건 배운 걸로 답, 모르는 건 인터넷 검색해서 알려줌
            text=(data.get("text") or data.get("word") or "").strip()
            b=baby.get_baby()
            b.note_user_here()
            self._json({"ok":True,"heard":text,"reply":b.chat(text)})
        else: self._json({"error":"not found"},404)

def main():
    # 보안: 프로그램 파일이 몰래 바뀌었으면 켜지 않는다. 맞으면 읽기 전용으로 잠근다.
    import sys, code_lock
    if not code_lock.startup_check(HERE):
        sys.exit(1)
    # 집의 부모 자리: 사용자, 사용자가 없을 땐 이 PC의 올라마(2026-12-09 사용자가 정함). 코드로 만든 가짜 부모는 시험에만.
    baby.PARENT_SEAT = True
    baby.get_baby()._env = None      # 다음 걸음에 부모 자리가 있는 집으로 다시 만든다
    srv=ThreadingHTTPServer(("127.0.0.1",PORT),Handler)
    print("─"*50)
    print(f" 아기가 깨어났다.  http://localhost:{PORT}")
    print(" 멈추려면 Ctrl + C.")
    print("─"*50)
    try: srv.serve_forever()
    except KeyboardInterrupt:
        baby.auto.stop(); print("\n 아기를 재웠습니다."); srv.shutdown()

if __name__=="__main__": main()
