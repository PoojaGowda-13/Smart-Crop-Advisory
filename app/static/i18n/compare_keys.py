import json
from pathlib import Path

base=Path(__file__).resolve().parent
en=json.loads((base/'en.json').read_text(encoding='utf-8'))
kn=json.loads((base/'kn.json').read_text(encoding='utf-8'))
missing_en=set(kn)-set(en)
missing_kn=set(en)-set(kn)
print(json.dumps({'missing_in_en':sorted(missing_en),'missing_in_kn':sorted(missing_kn),'english_count':len(en),'kannada_count':len(kn)},indent=2,ensure_ascii=False))
if missing_en or missing_kn:
    raise SystemExit(1)
