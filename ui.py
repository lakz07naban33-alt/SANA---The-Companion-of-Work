"""
Helper that opens the bundled index.html sphere UI in the default browser.
The actual UI is implemented in index.html (Three.js + WebSocket).
"""
import os
import webbrowser


def open_sphere_ui():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "index.html")
    url = "file://" + path
    webbrowser.open(url)
    return url
