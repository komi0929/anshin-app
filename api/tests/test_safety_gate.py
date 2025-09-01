import os, sys
# リポジトリルート（anshin-app）をパスに追加
here = os.path.dirname(__file__)
repo_root = os.path.abspath(os.path.join(here, ".."))
if repo_root not in sys.path:
    sys.path.append(repo_root)

from app.gates.safety import SafetyGate

gate = SafetyGate()

def eval_txt(txt, allergens_csv="wheat"):
    allergens = gate.parse_allergens(allergens_csv)
    return gate.evaluate_text(txt, allergens)

def test_affirmative_is_ok():
    js = eval_txt("グルテンフリー・小麦不使用の米粉ケーキ")
    assert js["status"] == "ok"
    assert js["confidence"] >= 0.5

def test_direct_wheat_is_ng():
    js = eval_txt("薄力粉を使ったスポンジケーキ")
    assert js["status"] == "ng"
    assert "薄力粉" in js["hit_allergens"]

def test_ambiguous_is_ng():
    js = eval_txt("小麦を使わないことも可能なパンケーキ（optional）")
    assert js["status"] == "ng"

def test_derived_strong_flour_is_ng():
    js = eval_txt("強力粉で作る食パン")
    assert js["status"] == "ng"
    assert "強力粉" in js["hit_allergens"]

def test_and_semantics_ok_when_no_hits_for_both():
    js = eval_txt("グルテンフリー・卵不使用のケーキ", "wheat,egg")
    assert js["status"] == "ok"

def test_and_semantics_ng_when_other_allergen_present():
    js = gate.evaluate_text("グルテンフリーだが卵を使用", gate.parse_allergens("wheat,egg"))
    assert js["status"] == "ng"
    assert any(("卵" in h) or ("egg" in h) for h in js["hit_allergens"])

def test_style_ng_detected():
    js = eval_txt("ケーキ風の豆腐デザート")
    assert js["status"] == "ng"

def test_wheat_free_en_is_ok():
    js = eval_txt("This is a wheat-free rice-flour cake recipe.")
    assert js["status"] == "ok"

def test_flour_en_is_ng():
    js = eval_txt("A simple cake with flour and sugar.")
    assert js["status"] == "ng"
    assert "flour" in js["hit_allergens"]

def test_negation_window_order_ok():
    js = eval_txt("小麦なしケーキ（米粉）")
    assert js["status"] == "ok"
