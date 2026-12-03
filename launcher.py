"""One-click Windows launcher; keeps server data beside the executable."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import urllib.request
import webbrowser

HOME = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent
URL = 'http://127.0.0.1:8765'


def ready():
    try:
        with urllib.request.urlopen(URL+'/api/status', timeout=.7) as response:
            status = json.loads(response.read())
            return 'audio' in status and 'levels' in status
    except Exception:
        return False


def main():
    if not ready():
        candidates = [os.environ.get('LOCALAPPDATA','')+'/Programs/Python/Python312/pythonw.exe',
                      shutil.which('pythonw'), shutil.which('python')]
        python = next((p for p in candidates if p and Path(p).is_file()), None)
        if not python:
            raise RuntimeError('Python could not be found. Install Python and the app requirements first.')
        log_dir=HOME/'data/logs';log_dir.mkdir(parents=True,exist_ok=True)
        env={**os.environ,'ALS_PORT':'8765','PYTHONUTF8':'1'}
        with (log_dir/'studio.log').open('ab') as log:
            process = subprocess.Popen([python,'-u',str(HOME/'server.py')],cwd=HOME,env=env,
                                       stdout=log,stderr=log,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        for _ in range(80):
            if ready():break
            if process.poll() is not None:
                raise RuntimeError('Light Studio could not start. See data/logs/studio.log.')
            time.sleep(.2)
        else:raise RuntimeError('Light Studio did not start in time. Check data/logs/studio.log.')
    chrome=Path(os.environ.get('PROGRAMFILES','C:/Program Files'))/'Google/Chrome/Application/chrome.exe'
    if chrome.is_file():
        subprocess.Popen([str(chrome),'--app=http://localhost:8765/'])
    else:webbrowser.open('http://localhost:8765/')


if __name__=='__main__':
    try:main()
    except Exception as exc:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,str(exc),'Light Studio',0x10)
