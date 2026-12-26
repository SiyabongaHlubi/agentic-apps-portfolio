import unittest
import io,json
from types import SimpleNamespace
from clipper_demo.__main__ import Handler
from clipper_demo.demo import new_state,candidates,decide
from clipper_demo.feedback_learning import review_snapshot, preference
from pathlib import Path
class Tests(unittest.TestCase):
    def test_three_advisory_states(self):
        rows=candidates(new_state());self.assertEqual(len(rows),3);self.assertEqual({r['advisory']['status'] for r in rows},{'supported_as_annotated','warning','manual_check'})
    def test_reject_reason_and_revision(self):
        state=new_state();before=candidates(state)
        with self.assertRaises(ValueError):decide(state,'demo-alpha',0,'rejected')
        self.assertEqual(before,candidates(state));decide(state,'demo-alpha',0,'rejected','not_a_highlight')
        self.assertEqual(len(candidates(state)),2)
        with self.assertRaises(ValueError):decide(state,'demo-alpha',0,'approved')
    def test_bounded_learning(self):
        state=new_state();_,p=review_snapshot(state,Path('.'),source='synthetic/demo-alpha.txt');self.assertTrue(p['payoff_type']['active'])
        delta,_=preference({'payoff_type':'comedy','duration':25},p);self.assertGreater(delta,0);self.assertLessEqual(delta,.025)
    def test_http_handler_without_socket(self):
        class Socket:
            def __init__(self,raw):self.r=io.BytesIO(raw);self.w=io.BytesIO()
            def makefile(self,*args):return self.r
            def sendall(self,b):self.w.write(b)
        class TestHandler(Handler):
            state=new_state()
            def log_message(self,*args):pass
        def request(method,path,body=None):
            data=json.dumps(body).encode() if body else b''
            raw=f'{method} {path} HTTP/1.0\r\nContent-Type: application/json\r\nContent-Length: {len(data)}\r\n\r\n'.encode()+data
            sock=Socket(raw);TestHandler(sock,('127.0.0.1',1),SimpleNamespace(server_port=8760));return sock.w.getvalue()
        self.assertIn(b'Clipper',request('GET','/'))
        response=request('GET','/api/review');self.assertIn(b'200 OK',response);self.assertIn(b'manual_check',response)
        self.assertIn(b'400 Bad Request',request('POST','/api/decision',{'id':'demo-alpha','revision':0,'review':'rejected'}))
        self.assertIn(b'200 OK',request('POST','/api/decision',{'id':'demo-alpha','revision':0,'review':'approved'}))
        self.assertIn(b'400 Bad Request',request('POST','/api/decision',{'id':'demo-alpha','revision':0,'review':'approved'}))
if __name__=='__main__':unittest.main()
