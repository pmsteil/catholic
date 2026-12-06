# /// script
# requires-python = ">=3.10"
# ///
"""Generate ONLY the gold crucifix (default) or, with --rope, ONLY the rope ring mask, with Gemini (4K).

Usage: GEMINI_API_KEY=... uv run gen_crucifix.py OUT.png [--rope]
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
rope = ("Simple flat black silhouette icon on pure white, top-down, symmetric: ONE single thick twisted rope (never doubled, "
        "never parallel ropes) forming a broken circle in a square image, like an embossed book-cover ornament. Four rope arcs. At the "
        "very top, very bottom, far left and far right, the single rope ties one compact decorative knot (a figure-eight knot, two "
        "interlaced loops, about three rope widths long). Four clean gaps on the diagonals where the rope ends are cut square. "
        "The rope is solid black with thin white diagonal lines between its three twisted strands, evenly spaced along its length. "
        "Rope thickness about 2 percent of the image width. No outlines-only drawing, no shading, no gray, no text.")
if "--rope" in sys.argv:
    prompt = rope
body = {"contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["IMAGE"],
                             "imageConfig": {"aspectRatio": "1:1" if "--rope" in sys.argv else "2:3", "imageSize": "4K"}}}
r = urllib.request.Request(
    "https://generativelanguage.googleapis.com/v1beta/models/gemini-3-pro-image:generateContent",
    data=json.dumps(body).encode(),
    headers={"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
d = json.load(urllib.request.urlopen(r, timeout=600))
img = next(p["inlineData"]["data"] for p in d["candidates"][0]["content"]["parts"] if "inlineData" in p)
open(sys.argv[1], "wb").write(base64.b64decode(img))
print("saved", sys.argv[1])
