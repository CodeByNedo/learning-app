import copy
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import urllib.error

import updates
import app_paths


class UpdateTests(unittest.TestCase):
    def release(self):
        return dict(tag_name='v0.3.0', draft=False, prerelease=False, published_at='2026-12-08T12:00:00Z', body='Ready',
            assets=[dict(name='Ajde-Setup-0.3.0.exe', state='uploaded',
            browser_download_url='https://github.com/CodeByNedo/learning-app/releases/download/v0.3.0/Ajde-Setup-0.3.0.exe')])

    def test_only_published_stable_newer_installer_is_offered(self):
        self.assertEqual(updates.release_update(self.release())['version'], '0.3.0')
        for change in [dict(draft=True),dict(prerelease=True),dict(published_at=None),dict(tag_name='v0.2.0'),
                       dict(tag_name='v0.1.0'),dict(tag_name='v0.3.0-beta'),dict(assets=[])]:
            self.assertIsNone(updates.release_update({**self.release(), **change}))
        release = self.release()
        release['assets'][0]['browser_download_url']='https://example.com/malware.exe'
        self.assertIsNone(updates.release_update(release))

    def test_installed_020_recognizes_published_021_installer(self):
        release=self.release()
        release['tag_name']='v0.2.1'
        release['assets'][0]['name']='Ajde-Setup-0.2.1.exe'
        release['assets'][0]['browser_download_url']='https://github.com/CodeByNedo/learning-app/releases/download/v0.2.1/Ajde-Setup-0.2.1.exe'
        with patch.object(updates,'APP_VERSION','0.2.0'):
            self.assertEqual(updates.release_update(release)['version'],'0.2.1')
            self.assertIsNone(updates.release_update(dict(release,draft=True)))
        with patch.object(updates,'APP_VERSION','0.2.1'):
            self.assertIsNone(updates.release_update(release))

    def test_offline_and_no_release_do_not_break_app(self):
        with patch('updates.urllib.request.urlopen',side_effect=OSError('offline')):
            self.assertEqual(updates.check_updates()['status'],'unavailable')
        error = urllib.error.HTTPError('https://api.github.com',404,'Not found',{},None)
        with patch('updates.urllib.request.urlopen',side_effect=error):
            self.assertEqual(updates.check_updates()['status'],'ok')
            self.assertIsNone(updates.check_updates()['available'])

    def test_release_api_uses_no_credentials_and_validates_response(self):
        with patch('updates.urllib.request.urlopen',return_value=io.BytesIO(json.dumps(self.release()).encode())) as mock:
            result = updates.check_updates()
        self.assertEqual(result['available']['version'],'0.3.0')
        request = mock.call_args.args[0]
        self.assertEqual(request.full_url,'https://api.github.com/repos/CodeByNedo/learning-app/releases/latest')
        self.assertNotIn('Authorization',request.headers)

    def test_installed_data_is_separate_from_assets(self):
        with patch('app_paths.FROZEN',True),patch.dict('os.environ',{'LOCALAPPDATA':'C:/Users/Example/AppData/Local'}):
            self.assertEqual(app_paths.data_directory(),Path('C:/Users/Example/AppData/Local/Ajde/data'))
            self.assertEqual(app_paths.environment_file(),app_paths.data_directory()/'.env')
        with patch('app_paths.FROZEN',False):
            self.assertEqual(app_paths.data_directory(),app_paths.ROOT/'instance')
