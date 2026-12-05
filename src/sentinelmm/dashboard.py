"""Self-contained offline replay and optional live HTTP dashboard, no third-party JS."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread, Lock
from time import sleep
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
from .simulator import simulate, generate_tape, MODES


def page(history=None, metadata=None):
    template=Path(__file__).with_name('arena.html').read_text(encoding='utf-8')
    payload={'history':history,'metadata':metadata or {}}
    return template.replace('__DATA__',json.dumps(payload,separators=(',',':')).replace('<','\\u003c'))

def serve(seed,steps,scenario,risk,port):
    metadata={'seed':seed,'steps':steps,'scenario':scenario}
    state={'history':[],'done':False,'error':None}; lock=Lock(); started=False
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            nonlocal started
            url=urlsplit(self.path)
            if url.path=='/':
                body=page(metadata=metadata).encode(); typ='text/html; charset=utf-8'
                with lock:
                    if not started:
                        started=True; Thread(target=run,daemon=True).start()
            elif url.path=='/state':
                try: since=max(0,int(parse_qs(url.query).get('since',['0'])[0]))
                except ValueError: self.send_error(400); return
                with lock:
                    since=min(since,len(state['history']))
                    body=json.dumps({**state,'history':state['history'][since:],'offset':since}).encode()
                typ='application/json'
            else: self.send_error(404); return
            self.send_response(200); self.send_header('Content-Type',typ); self.send_header('Cache-Control','no-store'); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
        def log_message(self,*args): pass
    def run():
        def cb(row):
            with lock: state['history'].append(row)
            sleep(.012)
        try: simulate(generate_tape(seed,steps,scenario),MODES,risk,callback=cb)
        except Exception as exc:
            with lock: state['error']=type(exc).__name__+': '+str(exc)
        finally:
            with lock: state['done']=True
    server=ThreadingHTTPServer(('127.0.0.1',port),Handler)
    print(f'Live dashboard: http://127.0.0.1:{port}',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
