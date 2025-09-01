# api/app/main.py
from typing import List, Dict, Any, Tuple
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import ORJSONResponse, HTMLResponse
import os, datetime, urllib.parse

from app.gates.safety import SafetyGate
from app.gates.type import TypeGate

# -------------------------
# App 基本設定
# -------------------------
app = FastAPI(
    title="Anshin Allergy API",
    version="1.0.0",
    default_response_class=ORJSONResponse,
)

# Next.js から呼べるように許可
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

safety_gate = SafetyGate()
type_gate = TypeGate(threshold=7)  # 7/10 以上で ok

# -------------------------
# ヘルスチェック
# -------------------------
@app.get("/api/v1/health")
def health():
    return {
        "status": "ok",
        "pipeline_version": "probe+SafetyGate+TypeGate+Score@2025-09-01+MMR",
        "dictVersion": "safety_3_0_28allergens_20250829.01",
        "gitSha": os.getenv("GIT_SHA", "dev"),
        "ts": datetime.datetime.utcnow().isoformat() + "Z",
    }

# -------------------------
# モック候補（検索実装前）
# -------------------------
def _mock_candidates() -> List[Dict[str, Any]]:
    return [
        {
            "title": "米粉のグルテンフリーケーキ",
            "url": "https://example.com/rice-cake",
            "ingredients": ["米粉", "きび砂糖", "豆乳", "米油"],
            "body": "材料: 米粉/きび砂糖/豆乳/米油\n作り方:\n1. 混ぜる\n2. 型に入れる\n3. 焼く\n" + "説明" * 60,
            "images": ["https://example.com/img/rice-cake.jpg"],
            "structured": True,
            "context": 0.6,
            "popularity": 0.5,
        },
        {
            "title": "小麦なしケーキ（米粉）",
            "url": "https://example.com/no-wheat-rice",
            "ingredients": ["米粉", "てんさい糖", "豆乳", "米油"],
            "body": "材料: a,b,c,d\n作り方:\n1) mix\n2) pour\n3) bake\n" + "desc" * 40,
            "images": ["https://example.com/img/nowheat.jpg"],
            "structured": False,
            "context": 0.6,
            "popularity": 0.45,
        },
        {
            "title": "This is a wheat-free rice-flour cake recipe.",
            "url": "https://example.com/wheat-free-en",
            "ingredients": ["rice flour", "soy milk", "sugar", "oil"],
            "body": "Ingredients: rice flour, soy milk, sugar, oil.\nDirections:\n1) mix\n2) bake\n3) cool\n" + "desc" * 60,
            "images": ["https://example.com/img/en.jpg"],
            "structured": True,
            "context": 0.6,
            "popularity": 0.5,
        },
        # TypeGate が落とすような弱い構造の例（安全側で残っても score は下げる）
        {
            "title": "材料少なめの豆腐ブラウニー",
            "url": "https://example.com/tofu-brownie",
            "ingredients": ["豆腐", "ココア", "砂糖"],
            "body": "参考のみ",
            "images": [],
            "structured": False,
            "context": 0.5,
            "popularity": 0.4,
        },
        # SafetyGateで落ちる例
        {
            "title": "薄力粉で作るスポンジケーキ",
            "url": "https://example.com/sponge",
            "ingredients": ["薄力粉", "砂糖", "卵", "牛乳"],
            "body": "説明" * 30,
            "images": [],
            "structured": False,
            "context": 0.4,
            "popularity": 0.4,
        },
        # 英語 flour だが wheat-free 近傍あり → ok
        {
            "title": "wheat-free cake using rice flour",
            "url": "https://example.com/rf",
            "ingredients": ["rice flour", "sugar", "oil", "water"],
            "body": "This is a wheat-free recipe using rice flour. Directions: 1) ... 2) ... 3) ..." + "desc" * 50,
            "images": [],
            "structured": True,
            "context": 0.55,
            "popularity": 0.45,
        },
        # ダミー
        {
            "title": "卵不使用の豆腐ブラウニー",
            "url": "https://example.com/eggfree-brownie",
            "ingredients": ["豆腐", "ココア", "砂糖", "米油"],
            "body": "手順:\n1)混ぜる\n2)焼く\n3)冷ます\n" + "説明" * 50,
            "images": [],
            "structured": True,
            "context": 0.55,
            "popularity": 0.45,
        },
    ]

# -------------------------
# 評価とスコア
# -------------------------
def _score_candidate(cand: Dict[str, Any], allergens: List[str]) -> Tuple[bool, Dict[str, Any]]:
    """1件を評価してスコア付け。戻り値: (keep可否, cand拡張)"""
    safe = safety_gate.evaluate_candidate(cand, allergens)
    cand["safety"] = safe

    # Safety NG は除外
    if safe.get("status") != "ok":
        return False, cand

    ty = type_gate.evaluate_candidate(cand)  # {"status","score",...}
    cand["type"] = ty

    # スコア計算（0..1）
    safety_num = 1.0  # ここまでで ok のみ残す
    trust = min(1.0, float(ty.get("score", 0)) / 10.0)
    context = float(cand.get("context", 0.6))
    popularity = float(cand.get("popularity", 0.5))

    score = 0.4 * safety_num + 0.3 * trust + 0.2 * context + 0.1 * popularity
    cand["score"] = round(score, 3)
    cand["score_breakdown"] = {
        "safety": round(safety_num, 3),
        "trust": round(trust, 3),
        "context": round(context, 3),
        "popularity": round(popularity, 3),
    }
    return True, cand

def _normalize_title(t: str) -> str:
    return "".join(ch.lower() for ch in (t or "") if ch.isalnum())

def _mmr_select(items: List[Dict[str, Any]], k: int = 3) -> Tuple[List[Dict[str, Any]], List[str]]:
    """簡易MMR: タイトル重複を排除して上位から採用"""
    seen = set()
    picked: List[Dict[str, Any]] = []
    removed: List[str] = []
    for it in items:
        nt = _normalize_title(it.get("title", ""))
        if nt in seen:
            removed.append(it.get("title", ""))
            continue
        seen.add(nt)
        picked.append(it)
        if len(picked) >= k:
            break
    return picked, removed

# -------------------------
# /api/v1/probe
# -------------------------
@app.get("/api/v1/probe")
def probe(
    q: str = Query("小麦 なし ケーキ"),
    allergens: str = Query("wheat"),
    context: str = Query("time"),
    limit: int = Query(10, ge=1, le=50),
    debug: int = Query(1, ge=0, le=1),
):
    allergen_list = safety_gate.parse_allergens(allergens)

    raw = _mock_candidates()

    kept: List[Dict[str, Any]] = []
    safety_filtered = 0
    templated_filtered = 0

    for cand in raw:
        keep, enriched = _score_candidate(cand, allergen_list)
        if not keep:
            safety_filtered += 1
            continue
        # TypeGate の NG 件数だけカウント（今回は除外しない）
        if enriched.get("type", {}).get("status") != "ok":
            templated_filtered += 1
        kept.append(enriched)

    # スコア降順
    kept.sort(key=lambda x: x.get("score", 0.0), reverse=True)

    # MMR（重複除去を兼ねる）
    topk, removed_titles = _mmr_select(kept, k=min(3, limit))

    return {
        "query": q,
        "checked_allergens": allergen_list,
        "context": context,
        "top3": topk,
        "meta": {
            "status": "ok",
            "zero_state": len(kept) == 0,
            "reason": "ok",
            "counters": {
                "youtube_blocked": 0,
                "safety_filtered": safety_filtered,
                "templated_filtered": templated_filtered,
                "top10_count": len(kept[:10]),
            },
            "mmr_applied": True,
        },
        "debug": {
            "kept_count": len(kept),
            "all_kept_titles": [c.get("title") for c in kept],
            "mmr_removed_titles": removed_titles,
        },
    }

# -------------------------
# 簡易 /evidence (任意)
# -------------------------
@app.get("/evidence", response_class=HTMLResponse)
def evidence_page(
    q: str = "time", allergens: str = "wheat", context: str = "time", limit: int = 10, debug: int = 1
):
    pv = "probe+SafetyGate+TypeGate+Score@2025-09-01+MMR"
    dv = "safety_3_0_28allergens_20250829.01"
    sha = os.getenv("GIT_SHA", "dev")

    qs = urllib.parse.urlencode(
        {"q": q, "allergens": allergens, "context": context, "limit": limit, "debug": debug}
    )

    html = f"""
    <html><body style="font-family:system-ui;padding:20px;line-height:1.6">
      <h1>Evidence Board（簡易版）</h1>
      <div style="padding:12px;background:#f7f7f7;border-radius:8px;">
        <div>API BASE: <code>http://localhost:8000</code></div>
        <div>pipeline_version: <b>{pv}</b></div>
        <div>dictVersion: <b>{dv}</b> / gitSha: <b>{sha}</b></div>
        <div style="margin-top:6px">
          <a href="/api/v1/health" target="_blank">/health を開く</a> ・
          <a href="/api/v1/probe?{qs}" target="_blank">生の /probe JSON を開く</a>
        </div>
      </div>
    </body></html>
    """
    return HTMLResponse(content=html)
