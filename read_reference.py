#!/usr/bin/env python3
import docx2txt
import sys

try:
    text = docx2txt.process(r'C:\Users\malik\Downloads\IUB Project Final Report.docx')
    print(text[:10000])
except ImportError:
    print("Installing docx2txt...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "docx2txt", "-q"])
    text = docx2txt.process(r'C:\Users\malik\Downloads\IUB Project Final Report.docx')
    print(text[:10000])
