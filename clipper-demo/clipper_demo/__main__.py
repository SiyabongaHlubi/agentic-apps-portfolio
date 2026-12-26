"""Run synthetic report (default) or local-only review web demo."""
import argparse,json,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from .demo import new_state,candidates,decide

PAGE=Path(__file__).with_name('index.html')
class Handler(BaseHTTPRequestHandler):
    state=new_state(); lock=threading.Lock()
    def out(self,body,code=200,content_type='application/json'):
        self.send_response(code);self.send_header('Content-Type',content_type);self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def payload(self,obj,code=200):self.out(json.dumps(obj).encode(),code)
    def do_GET(self):
        if self.path=='/': self.out(PAGE.read_bytes(),content_type='text/html; charset=utf-8')
        elif self.path=='/api/review':
            with self.lock: self.payload({'synthetic':True,'clips':candidates(self.state)})
        else:self.payload({'error':'Not found'},404)
    def do_POST(self):
        if self.path!='/api/decision':return self.payload({'error':'Not found'},404)
        # This demo is deliberately local, and never mutates real files.
        if self.headers.get('Origin') not in (None,f'http://127.0.0.1:{self.server.server_port}') or self.headers.get('Content-Type')!='application/json':return self.payload({'error':'Invalid origin or type'},403)
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=2048:raise ValueError('Invalid payload length')
            d=json.loads(self.rfile.read(n));
            with self.lock: result=decide(self.state,d['id'],d['revision'],d['review'],d.get('reason'))
        except (ValueError,KeyError,TypeError,AttributeError):return self.payload({'error':'Invalid/stale decision or rejection reason missing'},400)
        self.payload(result)

def main():
    p=argparse.ArgumentParser();p.add_argument('--serve',action='store_true');p.add_argument('--port',type=int,default=8760);a=p.parse_args()
    if a.serve:
        server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler)
        print(f'Synthetic review: http://127.0.0.1:{server.server_port}',flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass
        finally:server.server_close()
    else:print(json.dumps({'synthetic':True,'clips':candidates(new_state())},indent=2))
if __name__=='__main__':main()
