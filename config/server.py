import socket
from http.server import BaseHTTPRequestHandler, HTTPServer

class MyHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain")
        self.end_headers()
        response = f"Hello from {socket.gethostname()}!\n"
        self.wfile.write(response.encode())

print(f"Starting web server on {socket.gethostname()}...")
HTTPServer(('', 80), MyHandler).serve_forever()