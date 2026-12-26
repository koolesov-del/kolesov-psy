#!/usr/bin/env python3
"""Local iPhone preview; serves only the website files and supports video byte ranges."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import argparse, re, socket, subprocess
ROOT=Path(__file__).resolve().parent
FILES={'/':('index.html','text/html; charset=utf-8'),'/index.html':('index.html','text/html; charset=utf-8'),'/hero.mp4':('hero.mp4','video/mp4'),'/hero-poster.jpg':('hero-poster.jpg','image/jpeg'),'/hero-fallback.webp':('hero-fallback.webp','image/webp')}
FILES.update({'/request-relationships.webp':('request-relationships.webp', 'image/webp'),'/request-anxiety.webp':('request-anxiety.webp', 'image/webp'),'/request-self-worth.webp':('request-self-worth.webp', 'image/webp'),'/request-separation.webp':('request-separation.webp', 'image/webp'),'/request-emptiness.webp':('request-emptiness.webp', 'image/webp'),'/request-career.webp':('request-career.webp', 'image/webp'),'/request-parents.webp':('request-parents.webp', 'image/webp')})
def parse_range(value,size):
    if not value:return None
    match=re.fullmatch(r'bytes=(\d*)-(\d*)',value.strip())
    if not match or size<=0:raise ValueError('unsupported range')
    low,high=match.groups()
    if not low and not high:raise ValueError('empty range')
    if not low:
        suffix=int(high)
        if suffix<=0:raise ValueError('invalid suffix')
        return max(0,size-suffix),size-1
    first=int(low);last=min(int(high),size-1) if high else size-1
    if first>=size or first>last:raise ValueError('invalid range')
    return first,last
class Handler(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def do_GET(self):self.serve(True)
    def do_HEAD(self):self.serve(False)
    def serve(self,body):
        choice=FILES.get(urlsplit(self.path).path)
        if not choice:self.send_error(404);return
        file=ROOT/choice[0]
        if not file.is_file():self.send_error(404);return
        size=file.stat().st_size
        try:region=parse_range(self.headers.get('Range'),size)
        except ValueError:
            self.send_response(416);self.send_header('Content-Range',f'bytes */{size}');self.send_header('Content-Length','0');self.end_headers();return
        start,end=region or (0,size-1)
        self.send_response(206 if region else 200)
        self.send_header('Content-Type',choice[1])
        self.send_header('Accept-Ranges','bytes')
        self.send_header('Content-Length',str(end-start+1))
        self.send_header('Cache-Control','no-store')
        if region:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
        self.end_headers()
        if not body:return
        try:
            with file.open('rb') as stream:
                stream.seek(start);remaining=end-start+1
                while remaining>0:
                    chunk=stream.read(min(65536,remaining))
                    if not chunk:break
                    self.wfile.write(chunk);remaining-=len(chunk)
        except (BrokenPipeError,ConnectionResetError):pass
def main():
    parser=argparse.ArgumentParser(description='Local site preview with MP4 seeking support')
    parser.add_argument('--host',default='0.0.0.0');parser.add_argument('--port',type=int,default=8765)
    args=parser.parse_args()
    server=ThreadingHTTPServer((args.host,args.port),Handler)
    print(f'Mac: http://localhost:{args.port}/')
    addresses=[]
    for interface in ('en0','en1'):
        try:
            ip=subprocess.check_output(['/usr/sbin/ipconfig','getifaddr',interface],stderr=subprocess.DEVNULL,text=True).strip()
            if ip and ip not in addresses:addresses.append(ip)
        except (OSError,subprocess.CalledProcessError):pass
    if not addresses:
        try:addresses=[ip for ip in socket.gethostbyname_ex(socket.gethostname())[2] if not ip.startswith('127.')]
        except OSError:pass
    for ip in addresses:print(f'iPhone (same Wi-Fi): http://{ip}:{args.port}/')
    if not addresses:print('iPhone: http://<IP Mac in Wi-Fi settings>:'+str(args.port)+'/')
    print('Ctrl+C to stop. Use a trusted local network.',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
if __name__=='__main__':main()
