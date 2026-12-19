import json
from pathlib import Path


def flatten_keys(data, prefix=''):
    keys=set()
    for key,value in data.items():
        full=f'{prefix}.{key}' if prefix else key
        if isinstance(value,dict): keys.update(flatten_keys(value,full))
        else: keys.add(full)
    return keys


def test_no_hindi_script():
    base=Path(__file__).resolve().parent.parent/'app'/'static'/'i18n'
    en=(base/'en.json').read_text(encoding='utf-8')
    kn=(base/'kn.json').read_text(encoding='utf-8')
    # Devanagari Unicode range is used by Hindi and other scripts.
    assert not any('\u0900' <= ch <= '\u097F' for ch in en+kn)


def test_translation_files_have_matching_keys():
    base=Path(__file__).resolve().parent.parent/'app'/'static'/'i18n'
    en=json.loads((base/'en.json').read_text(encoding='utf-8'))
    kn=json.loads((base/'kn.json').read_text(encoding='utf-8'))
    assert flatten_keys(en)==flatten_keys(kn)
