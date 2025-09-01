from fastapi import APIRouter, Query
from typing import Optional, List
from .types import SearchRequest, SearchResponse, Card, MetaCounters

router = APIRouter()

# モック候補（YouTube除外済みの想定）
MOCK_CARDS = [
    Card(title="基本の米粉タルト", url="https://example.com/r1", site="example.com", parseSource="html_strong", type_reason="heuristics>=7"),
    Card(title="グルテンフリータルト", url="https://cookpad.com/recipe/123", site="cookpad.com", parseSource="jsonld"),
    Card(title="小麦不使用の映えタルト", url="https://kurashiru.com/recipes/456", site="kurashiru.com", parseSource="jsonld"),
    Card(title="強HTMLレシピ", url="https://blog.example.co.jp/post", site="example.co.jp", parseSource="html_strong"),
]

def make_response(query: str, allergens: List[str], context: Optional[str], k: int) -> SearchResponse:
    items10 = MOCK_CARDS[: min(10, k, len(MOCK_CARDS))]
    items3  = MOCK_CARDS[: min(3, len(items10))]

    counters = MetaCounters(
        candidates_fetched=12,
        structured_candidates=2,
        html_strong_candidates=2,
        youtube_blocked=0,
        safety_filtered=0,
        templated_filtered=0,
        top3_count=len(items3),
        top10_count=len(items10),
        stepwise_passes=3,
    )

    return SearchResponse(
        query=query,
        checked_allergens=allergens,
        context=context,
        top3=items3 + [None] * (3 - len(items3)),
        top10=items10 + [None] * (10 - len(items10)),
        meta={
            "status": "ok",
            "zero_state": len(items10) == 0 and len(items3) == 0,
            "reason": None if len(items10) == 10 and len(items3) == 3 else "insufficient_candidates",
            "counters": counters.dict(),
        },
    )

@router.get("/probe")
async def probe(query: str = Query(...), allergens: Optional[str] = "", context: Optional[str] = "time", limit: int = 10, debug: int = 1):
    al = [a for a in (allergens or "").split(",") if a]
    return make_response(query, al, context, limit)

@router.post("/search")
async def search(payload: SearchRequest):
    return make_response(payload.query, payload.allergens, payload.context, payload.top_k)