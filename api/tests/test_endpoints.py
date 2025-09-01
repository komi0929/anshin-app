# api/tests/test_endpoints.py
import requests

BASE = "http://localhost:8000"

def test_health_contract():
    r = requests.get(f"{BASE}/api/v1/health", timeout=5)
    assert r.status_code == 200
    js = r.json()
    # 返却キーの存在（現行仕様）
    for k in ["status", "pipeline_version", "dictVersion", "gitSha", "ts"]:
        assert k in js
    assert js["status"] == "ok"
    assert isinstance(js["pipeline_version"], str)

def test_probe_contract():
    params = {
        "q": "小麦 なし ケーキ",
        "allergens": "wheat",
        "context": "time",
        "limit": 10,
        "debug": 1,
    }
    r = requests.get(f"{BASE}/api/v1/probe", params=params, timeout=10)
    assert r.status_code == 200
    js = r.json()

    # トップレベルの必須フィールド
    for k in ["query", "checked_allergens", "context", "top3", "meta"]:
        assert k in js

    # アレルゲンANDセマンティクス：指定通り保持
    assert js["checked_allergens"] == ["wheat"]

    # top3 の各候補に Gate 結果とスコアがある
    assert isinstance(js["top3"], list) and len(js["top3"]) <= 10
    assert all("safety" in c and "type" in c and "score" in c for c in js["top3"])

    # メタ情報（カウンタ＆MMRフラグ）
    meta = js["meta"]
    for k in ["status", "reason", "counters"]:
        assert k in meta
    ctr = meta["counters"]
    for k in ["youtube_blocked", "safety_filtered", "templated_filtered", "top10_count"]:
        assert k in ctr and isinstance(ctr[k], int)

    assert "mmr_applied" in meta and isinstance(meta["mmr_applied"], bool)
