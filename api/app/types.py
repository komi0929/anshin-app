# api/tests/test_type_gate.py
import os, sys
here = os.path.dirname(__file__)
repo_root = os.path.abspath(os.path.join(here, ".."))
if repo_root not in sys.path:
    sys.path.append(repo_root)

from app.gates.type import TypeGate
gate = TypeGate(threshold=7)

def cand(**kw):
    base = {
        "title": "テストレシピ",
        "url": "https://example.com/x",
        "ingredients": ["a","b","c","d"],
        "body": "材料: a,b,c,d\n作り方:\n1. do\n2. do\n3. do\n" + ("説明" * 50),
        "images": ["https://example.com/img.jpg"],
        "structured": True
    }
    base.update(kw)
    return base

def test_ok_minimal_7of10():
    js = gate.evaluate_candidate(cand())
    assert js["status"] == "ok" and js["score"] >= 7

def test_ng_when_ingredients_less_than_4():
    js = gate.evaluate_candidate(cand(ingredients=["a","b","c"]))
    assert js["status"] == "ng"

def test_ng_when_no_steps():
    js = gate.evaluate_candidate(cand(body="材料: a,b,c,d\n作り方:\n- 参考のみ"))
    assert js["status"] == "ng"

def test_ok_with_en_headings():
    body = "Ingredients: a, b, c, d\nDirections:\n1) mix\n2) pour\n3) bake\n" + ("desc" * 50)
    js = gate.evaluate_candidate(cand(body=body))
    assert js["status"] == "ok"

def test_url_must_be_http():
    js = gate.evaluate_candidate(cand(url="ftp://example.com/x"))
    assert "url_http" in js["failed"]

def test_body_len_requirement():
    js = gate.evaluate_candidate(cand(body="短い"))
    assert "body_len_ge100" in js["failed"]

def test_images_required():
    js = gate.evaluate_candidate(cand(images=[]))
    assert "has_image" in js["failed"]

def test_structured_flag_helps():
    js = gate.evaluate_candidate(cand(structured=False))
    assert "has_structured_data" in js["failed"]
