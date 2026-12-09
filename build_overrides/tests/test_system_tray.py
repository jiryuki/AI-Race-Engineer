import sys
import types
import unittest
from unittest import mock

from dashboard.app import RaceEngineerApp


class FakeIcon:
    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs
        self.started = False

    def run(self):
        self.started = True

    def stop(self):
        pass


class FakeThread:
    def __init__(self, target=None, **kwargs):
        self.target = target
        self.started = False

    def start(self):
        self.started = True


class FakeDraw:
    def rounded_rectangle(self, *args, **kwargs):
        pass

    def text(self, *args, **kwargs):
        pass


class SystemTrayTests(unittest.TestCase):
    def test_tray_icon_is_created_and_started(self):
        pystray = types.SimpleNamespace(
            Menu=lambda *items: items,
            MenuItem=lambda *args, **kwargs: (args, kwargs),
            Icon=FakeIcon,
        )
        pil_image = types.SimpleNamespace(new=lambda *args, **kwargs: object())
        pil_draw = types.SimpleNamespace(Draw=lambda _image: FakeDraw())
        pil = types.SimpleNamespace(Image=pil_image, ImageDraw=pil_draw)
        app = object.__new__(RaceEngineerApp)
        app.settings = {"background_mode_enabled": True}
        app._tray_icon = None
        app._tray_thread = None
        app._voice_info = lambda _message: None
        with mock.patch.dict(sys.modules, {
            "pystray": pystray, "PIL": pil, "PIL.Image": pil_image, "PIL.ImageDraw": pil_draw,
        }), mock.patch("dashboard.app.threading.Thread", FakeThread):
            self.assertTrue(app._start_tray_icon())
        self.assertIsInstance(app._tray_icon, FakeIcon)
        self.assertTrue(app._tray_thread.started)

    def test_window_close_hides_when_background_mode_enabled(self):
        app = object.__new__(RaceEngineerApp)
        app.settings = {"background_mode_enabled": True}
        app.hidden = False
        app._hide_to_tray = lambda: setattr(app, "hidden", True)
        app._exit_application = lambda: setattr(app, "exited", True)
        RaceEngineerApp._on_close(app)
        self.assertTrue(app.hidden)
        self.assertFalse(hasattr(app, "exited"))

    def test_window_close_exits_when_background_mode_disabled(self):
        app = object.__new__(RaceEngineerApp)
        app.settings = {"background_mode_enabled": False}
        app._hide_to_tray = lambda: setattr(app, "hidden", True)
        app._exit_application = lambda: setattr(app, "exited", True)
        RaceEngineerApp._on_close(app)
        self.assertTrue(app.exited)
        self.assertFalse(hasattr(app, "hidden"))


if __name__ == "__main__":
    unittest.main()
