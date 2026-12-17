"""WSGI entrypoint for Gunicorn; shares the development API implementation."""
import io
import json
from email.message import Message
from http import HTTPStatus
from urllib.parse import quote
import server as s

class WSGIHandler(s.Handler):
    def __init__(self, environ):
        self.command = environ["REQUEST_METHOD"]
        self.path = quote(environ.get("PATH_INFO","/"),safe="/")
        if environ.get("QUERY_STRING"):
            self.path += "?"+environ["QUERY_STRING"]
        self.headers = Message()
        for key,value in environ.items():
            if key.startswith("HTTP_"):
                self.headers[key[5:].replace("_","-")] = value
        for key in ("CONTENT_TYPE","CONTENT_LENGTH"):
            if environ.get(key):
                self.headers[key.replace("_","-")] = environ[key]
        self.rfile = environ["wsgi.input"]
        self.client_address = (environ.get("REMOTE_ADDR","127.0.0.1"),0)
        self.response = None

    def respond(self, status, body, cookie=None, content_type="application/json"):
        payload = json.dumps(body).encode() if content_type=="application/json" else body
        headers=[("Content-Type",content_type),("Content-Length",str(len(payload))),("Cache-Control","no-store"),
                 *s.security_headers()]
        if cookie:
            headers.append(("Set-Cookie",cookie))
        self.response=(status,headers,payload)

def create_app():
    s.validate_config()
    s.init_db()
    def application(environ,start_response):
        handler=WSGIHandler(environ)
        if handler.command=="GET":
            handler.do_GET()
        elif handler.command in ("POST","PUT"):
            handler.dispatch()
        else:
            handler.respond(405,{"error":"Method not allowed."})
        status,headers,payload=handler.response
        start_response(str(status)+" "+HTTPStatus(status).phrase,headers)
        return [payload]
    return application
