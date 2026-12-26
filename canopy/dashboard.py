"""Self-contained reports. The browser has no audit or network capability."""

from importlib.resources import files
from .records import encode, publish


def html(data, exposure=None):
    web = files("canopy").joinpath("web")
    doc = web.joinpath("report.html").read_text()
    payload = encode({"data": data, "exposure": exposure}).decode().replace("<", "\\u003c")
    return (
        doc.replace("/*STYLES*/", web.joinpath("report.css").read_text())
        .replace("/*APP*/", web.joinpath("report.js").read_text())
        .replace("/*DATA*/", payload)
    ).encode()


def dashboard(path, data, exposure=None):
    publish(path, html(data, exposure))
