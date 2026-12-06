# /// script
# requires-python = ">=3.10"
# ///
"""Generate ONLY the gold crucifix with Gemini (4K) on a plain white background.

Usage: GEMINI_API_KEY=... uv run gen_crucifix.py OUT.png
Then cut out the background with: uv run cutout.py OUT.png assets/crucifix.png
"""
import os, sys, json, base64, urllib.request

if "--help" in sys.argv or len(sys.argv) < 2:
    print(__doc__); sys.exit()
prompt = ("A single gold matte metal Catholic crucifix with the corpus of Christ, reverent, frontal, straight-on view, "
          "centered, isolated on a plain pure white background, no shadow, no text, no other objects. Classic proportions: "
          "tall plain upright, crossbar near the top, no INRI sign, slender corpus with arms outstretched, head bowed to "
          "the right, crown of thorns, loincloth, feet on a small footrest, brushed antique gold bronze matte finish, "
          "studio product photograph, sharp fine detail.")
body = {"contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["IMAGE"],
                             "imageConfig": {"aspectRatio": "2:3", "imageSize": "4K"}}}
r = urllib.request.Request(
    "https://generativelanguage.googleapis.com/v1beta/models/gemini-3-pro-image:generateContent",
    data=json.dumps(body).encode(),
    headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
d = json.load(urllib.request.urlopen(r, timeout=600))
img = next(p["inlineData"]["data"] for p in d["candidates"][0]["content"]["parts"] if "inlineData" in p)
open(sys.argv[1], "wb").write(base64.b64decode(img))
print("saved", sys.argv[1])
