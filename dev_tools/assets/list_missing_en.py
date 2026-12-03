"""List ButtonWrappers that have Chinese templates but no global_en/share template.

    python -m dev_tools.assets.list_missing_en [module ...]
"""
import glob
import os
import re
import sys


def iter_missing(modules=None):
    for f in sorted(glob.glob('tasks/**/assets/assets_*.py', recursive=True)):
        mod = os.path.normpath(f).split(os.sep)[1]
        if modules and mod not in modules:
            continue
        src = open(f, encoding='utf-8').read()
        for m in re.finditer(r"(\w+) = ButtonWrapper\(\n    name='\w+',(.*?)\n\)\n", src, re.S):
            name, body = m.groups()
            langs = set(re.findall(r"\n    (\w+)=(?:Button\(|\[)", body))
            if langs & {'cn', 'global_cn'} and not (langs & {'share', 'global_en'}):
                area = re.search(r"global_cn=\[?\s*(?:Button\()?\s*file='([^']+)',\s*area=\(([^)]*)\)", body)
                yield mod, name, (area.group(2) if area else '?'), (area.group(1) if area else '')


if __name__ == '__main__':
    for mod, name, area, file in iter_missing(sys.argv[1:] or None):
        print(f'{mod}\t{name}\t{area}\t{file}')
