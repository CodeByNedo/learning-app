from pathlib import Path
import re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from version import APP_VERSION
path=Path(__file__).with_name('version-info.txt')
text=path.read_text(encoding='utf-8')
version=tuple(map(int,APP_VERSION.split('.')))+(0,)
text=re.sub(r'filevers=\([^)]*\)','filevers='+str(version),text)
text=re.sub(r'prodvers=\([^)]*\)','prodvers='+str(version),text)
for field in ('FileVersion','ProductVersion'):
    text=re.sub(r"StringStruct\('"+field+r"','[^']*'\)","StringStruct('"+field+"','"+APP_VERSION+"')",text)
path.write_text(text,encoding='utf-8')
