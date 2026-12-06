import io
import json
import struct
import unittest
from unittest.mock import Mock, patch

from civit_helper import native_host


def framed(value):
    data = json.dumps(value).encode('utf-8')
    return io.BytesIO(struct.pack('<I', len(data)) + data)


def reply(stream):
    raw = stream.getvalue()
    return json.loads(raw[4:4 + struct.unpack('<I', raw[:4])[0]])


class NativeHostTests(unittest.TestCase):
    def test_open_launches_gui_detached_when_no_window(self):
        out = io.BytesIO()
        popen = Mock()
        result = native_host.open_gui(find=lambda: 0, popen=popen)
        self.assertEqual(result, 'launched')
        command = popen.call_args.args[0]
        self.assertTrue(command[0].lower().endswith('pythonw.exe'))
        self.assertEqual(command[-1], 'gui')  # opens the window only, never 'run'
        self.assertTrue(popen.call_args.kwargs['creationflags'] & native_host.DETACHED_PROCESS)
        with patch.object(native_host, 'open_gui', return_value='launched'):
            self.assertEqual(native_host.main(framed({'action': 'open'}), out), 0)
        self.assertEqual(reply(out), {'ok': True, 'result': 'launched'})

    def test_existing_window_is_focused_not_duplicated(self):
        popen = Mock()
        with patch.object(native_host.ctypes, 'windll', Mock()):
            self.assertEqual(native_host.open_gui(find=lambda: 42, popen=popen), 'focused')
        popen.assert_not_called()

    def test_unknown_action_is_rejected(self):
        out = io.BytesIO()
        with patch.object(native_host, 'open_gui') as open_gui:
            self.assertEqual(native_host.main(framed({'action': 'run'}), out), 1)
        open_gui.assert_not_called()
        self.assertEqual(reply(out), {'ok': False, 'error': 'unknown_action'})

    def test_manifest_allows_only_this_extension(self):
        data = native_host.manifest('C:/x/host.bat', 'a' * 32)
        self.assertEqual(data['allowed_origins'], ['chrome-extension://' + 'a' * 32 + '/'])
        self.assertEqual(data['name'], 'com.cth.civit_helper')


if __name__ == '__main__':
    unittest.main()
