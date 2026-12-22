"""사이트 한 화면 시험(2026-12-07 사용자가 '사이트 화면이 이상하잖아, 저렇게 되어 있는데 내가 어떻게 학습시키고 알 수 있을까'
— 시안을 보여 주고 시안대로 함).

  1. 첫 화면에 세 칸(아기에게 말하기·가르치기 / 아기가 지금 하는 것 / 아기가 배운 것)이 있음. 옛 화면(/old)은 없음
     (2026-12-08 사용자가 통째로 빼기로 함 — 아기처럼_바꾸기_목록.txt 바).
  2. /view: 살게 한 뒤 위 줄(나이·단계·읽은 글·배운 말투·사람 부탁), 지금 하는 것(보는 화면·찾는 것·방금 한 일),
     배운 것(말투·반응 말·최근에 읽은 것·사람 부탁), 아기가 물어본 것, 자동 상태·설정이 옴.
  3. 말하기 → 아기가 대답 → 👍 누르면 그 말투에 한 것이 맞았다고 배움(배운 말투에 나타남).
서버를 빈 자리(127.0.0.1)에 띄워 시험 — 인터넷 안 씀.
"""
import http.client
import json
import socket
import threading

import baby
import server


def check(name, ok):
    print(("통과 " if ok else "실패 ") + name)
    return bool(ok)


def main():
    results = []
    with socket.socket() as sk:
        sk.bind(("127.0.0.1", 0)); port = sk.getsockname()[1]
    server.PORT = port
    srv = server.ThreadingHTTPServer(("127.0.0.1", port), server.Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def call(method, path, body=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=120)
        h = {"Host": f"127.0.0.1:{port}"}
        if body is not None:
            h["Content-Type"] = "application/json"
            body = json.dumps(body).encode()
        c.request(method, path, body=body, headers=h)
        r = c.getresponse(); data = r.read(); c.close()
        return r.status, data

    st, page = call("GET", "/")
    html = page.decode("utf-8")
    st_old, _ = call("GET", "/old")
    st_ico, _ = call("GET", "/favicon.ico")
    results.append(check(f"첫 화면 세 칸({st}), 옛 화면은 없음({st_old}), 아이콘 물음은 빈 대답({st_ico})",
                         st == 200 and all(k in html for k in ("아기에게 말하기", "아기가 지금 하는 것", "아기가 배운 것"))
                         and "/old" not in html and st_old == 404 and st_ico == 204))

    call("POST", "/live", {"steps": 30})
    st, body = call("POST", "/view", {})
    v = json.loads(body)
    top, now, learned = v.get("top") or {}, v.get("now") or {}, v.get("learned") or {}
    results.append(check(f"/view: 위 줄 {sorted(top)}, 지금 하는 것 {sorted(now)}(화면 {((now.get('화면') or {}).get('kind'))}, "
                         f"방금 한 일 {len(now.get('방금 한 일') or [])}줄), 배운 것 {sorted(learned)}, 자동 {('running' in (v.get('auto') or {}))}",
                         st == 200 and v.get("ok") and top.get("걸음", 0) >= 30
                         and {"나이", "단계", "읽은 글", "배운 말투", "사람 부탁"} <= set(top)
                         and {"화면", "찾는 것", "방금 한 일"} <= set(now) and now.get("방금 한 일")
                         and {"말투", "좋다는 말", "아니라는 말", "최근에 읽은 것", "사람 부탁"} <= set(learned)
                         and isinstance(v.get("questions"), list) and "running" in (v.get("auto") or {})
                         and "internet" in (v.get("settings") or {})))

    # 아기가 본 적 있는 것으로 말함(바탕화면의 '시계.exe') — 가리킨 것·같이 보는 것·아는 것이 아닌 말은 붙잡지 않음(진행기록 143)
    st, body = call("POST", "/chat", {"text": "시계 찾아줘"})
    reply = (json.loads(body).get("reply") or {})
    st2, body2 = call("POST", "/feedback", {"good": True})
    fb = json.loads(body2).get("learned") or {}
    st3, body3 = call("POST", "/view", {})
    frames = [f["말투"] for f in (json.loads(body3).get("learned") or {}).get("말투") or []]
    results.append(check(f"말하기 → 아기 '{reply.get('say')}' → 👍 {fb.get('applied')}('{fb.get('about')}'에 {fb.get('option')}), 배운 말투 {frames[:4]}",
                         st == 200 and reply.get("say") is not None and fb.get("applied")
                         and any("찾아" in f for f in frames)))
    srv.shutdown()
    print(f"{sum(results)}/{len(results)} 통과")
    return 0 if all(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
