"""Packaged entry point; popup mode uses the same executable without a console."""
import sys


if __name__ == '__main__':
    if '--checkpoint-popup' in sys.argv or '--ipc-smoke' in sys.argv or '--floating-timer' in sys.argv:
        if getattr(sys,'frozen',False):
            import ctypes, msvcrt, os
            kernel=ctypes.windll.kernel32
            kernel.GetStdHandle.restype=ctypes.c_void_p
            sys.stdout=os.fdopen(msvcrt.open_osfhandle(kernel.GetStdHandle(-11),os.O_WRONLY),'w',encoding='utf-8')
        if '--ipc-smoke' in sys.argv:
            print('resume',flush=True)
            sys.exit(0)
        floating = '--floating-timer' in sys.argv
        flag = '--floating-timer' if floating else '--checkpoint-popup'
        sys.argv = [sys.argv[0], sys.argv[sys.argv.index(flag) + 1]]
        if floating:
            from floating_timer import main
        else:
            from checkpoint_popup import main
        main()
    elif '--smoke-test' in sys.argv:
        import json
        import app
        from version import APP_VERSION
        from app_paths import ROOT
        with app.app.test_client() as client:
            assert client.get('/').status_code == 200
            assert client.get('/static/app.js').status_code == 200
            assert client.get('/api/state').status_code == 200
            assert (ROOT / 'assets' / 'ajde.ico').is_file()
        (app.DATA / 'smoke-test.json').write_text(json.dumps({'ok': True, 'version': APP_VERSION}), encoding='utf-8')
    else:
        from desktop import main
        main()
