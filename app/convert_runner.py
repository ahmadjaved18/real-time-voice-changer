"""Isolated conversion worker — runs ONE conversion in its own process.
The web server spawns this so the AI can never crash the server itself.
Usage: python app/convert_runner.py <in_wav> <out_wav> <voice> <pitch> <index_rate> <protect>
"""
import sys
import os
import shutil

import engine  # sets up Applio paths + chdir, provides convert()

inp = sys.argv[1]
out = sys.argv[2]
voice = sys.argv[3]
pitch = int(sys.argv[4])
index_rate = float(sys.argv[5])
protect = float(sys.argv[6])

res = engine.convert(inp, voice, pitch=pitch, index_rate=index_rate, protect=protect)
if os.path.abspath(res) != os.path.abspath(out):
    shutil.copy(res, out)
print("OK", out)
