"""Round 127: the local server only accepts requests from its own page.

  1. the page itself (same Host, same Origin, JSON) works
  2. another website's request (foreign Origin) is refused — e.g. /reset, /talk
  3. a form-like POST (text/plain) is refused (cannot be sent silently by other sites)
  4. a different Host (DNS rebinding) is refused, also for GET
Runs the server on a free port on 127.0.0.1 in a temporary folder; no network.
"""
import http.client
import json
import socket
import threading

import baby
import server

with socket.socket() as sk:
    sk.bind(("127.0.0.1", 0)); port = sk.getsockname()[1]
server.PORT = port
srv = server.ThreadingHTTPServer(("127.0.0.1", port), server.Handler)
threading.Thread(target=srv.serve_forever, daemon=True).start()


def call(method, path, body=None, headers=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
    h = {"Host": f"127.0.0.1:{port}"}
    h.update(headers or {})
    c.request(method, path, body=body, headers=h)
    r = c.getresponse(); data = r.read(); c.close()
    return r.status, data


own = {"Origin": f"http://127.0.0.1:{port}", "Content-Type": "application/json"}
st, _ = call("POST", "/stats", b"{}", own)
st_get, _ = call("GET", "/stats")
assert st == 200 or st_get == 200, (st, st_get)
st, body = call("POST", "/growth", b"{}", own)
assert st == 200 and json.loads(body)["ok"], st
print("own page ok", flush=True)

lived = baby.get_baby().lived
for path, payload in (("/reset", b"{}"), ("/talk", json.dumps({"word": "메모장 실행해줘"}).encode())):
    st, _ = call("POST", path, payload, {"Origin": "https://evil.example", "Content-Type": "application/json"})
    assert st == 403, (path, st)
    st, _ = call("POST", path, payload, {"Content-Type": "text/plain"})
    assert st == 403, (path, "text/plain", st)
assert baby.get_baby().lived == lived and not (baby.get_baby().current_goal or {}).get("word")
print("other sites refused ok", flush=True)

st, _ = call("GET", "/stats", headers={"Host": f"evil.example:{port}"})
assert st == 403, st
st, _ = call("POST", "/growth", b"{}", {"Host": f"evil.example:{port}", "Content-Type": "application/json"})
assert st == 403, st
print("other hosts refused ok", flush=True)
srv.shutdown()
print("ROUND127_SERVER_SECURITY_OK", flush=True)
