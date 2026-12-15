import os, zipfile
BASE = os.path.dirname(os.path.abspath(__file__)); name = "OGDCL_M4_Procurement"
with zipfile.ZipFile(f"{BASE}/{name}.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for root, _, files in os.walk(BASE):
        if "__pycache__" in root: continue
        for f in files:
            if f.endswith(".zip"): continue
            p = os.path.join(root, f); z.write(p, os.path.join(name, os.path.relpath(p, BASE)))
print("wrote", name + ".zip")
