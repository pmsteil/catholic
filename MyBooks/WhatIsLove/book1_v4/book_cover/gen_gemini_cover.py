#!/usr/bin/env python3
"""Make cover drafts with Gemini from a prompts JSON. Usage: gen_gemini_cover.py PROMPTS.json OUTDIR KEY [KEY...] [--model M]
The JSON has a "common" text and one text per KEY; each image is saved as OUTDIR/gemini-KEY.png. Needs GEMINI_API_KEY."""
import os, sys, json, base64, urllib.request, pathlib
a = sys.argv[1:]; model = "gemini-3-pro-image"
if "--model" in a: i = a.index("--model"); model = a[i+1]; del a[i:i+2]
prompts = json.load(open(a[0])); out = pathlib.Path(a[1]); out.mkdir(exist_ok=True)
for key in a[2:]:
    body = {"contents": [{"parts": [{"text": prompts["common"] + " " + prompts[key]}]}],
            "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": {"aspectRatio": "2:3"}}}
    r = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode(), headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json"})
    try:
        d = json.load(urllib.request.urlopen(r, timeout=240))
        img = next(p["inlineData"]["data"] for p in d["candidates"][0]["content"]["parts"] if "inlineData" in p)
        f = out / f"gemini-{key}.png"; f.write_bytes(base64.b64decode(img)); print("saved", f)
    except Exception as e:
        print("FAIL", key, e)
