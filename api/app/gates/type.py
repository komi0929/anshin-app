# api/app/gates/type.py
import re
from typing import Dict, List, Any

class TypeGate:
    """
    Evaluate recipe "type strength" with 10 signals.
    MUST: ingredients >= 4 AND steps >= 3. If either fails => NG.
    """
    def __init__(self, threshold: int = 7):
        self.threshold = threshold
        self._heads_ing = ["材料", "Ingredients"]
        self._heads_steps = ["作り方", "手順", "Directions", "Steps", "Method"]
        self._step_markers = [
            r"\n\d+\.", r"\n\d+\)", r"\n- ", r"\n\* ", r"\n・", r"\n①", r"\n②", r"\n③",
            r"Step\s*\d+", r"STEP\s*\d+"
        ]
        self._step_re = re.compile("|".join(self._step_markers))

    def _text(self, s: Any) -> str:
        return "" if s is None else str(s)

    def _count_steps(self, body: str) -> int:
        return len(self._step_re.findall("\n" + (body or "")))

    def _count_ingredients(self, ingredients: Any) -> int:
        if isinstance(ingredients, list):
            return len([x for x in ingredients if str(x).strip()])
        if isinstance(ingredients, str):
            parts = re.split(r"[,、\n・/]+", ingredients)
            return len([p for p in parts if p.strip()])
        return 0

    def evaluate_candidate(self, cand: Dict[str, Any]) -> Dict[str, Any]:
        title = self._text(cand.get("title"))
        body = self._text(cand.get("body"))
        url  = self._text(cand.get("url"))
        ingredients = cand.get("ingredients")
        images = cand.get("images")
        structured = bool(cand.get("structured"))

        passed: List[str] = []
        failed: List[str] = []
        reasons: List[str] = []

        # 1) title present
        (passed if len(title.strip()) >= 3 else failed).append("title_present")
        # 2) url is http(s)
        (passed if (url.startswith("http://") or url.startswith("https://")) else failed).append("url_http")

        # 3) ingredients >= 4  (MUST)
        ing_count = self._count_ingredients(ingredients)
        if ing_count >= 4:
            passed.append("ingredients_ge4")
        else:
            failed.append("ingredients_ge4")
            reasons.append(f"ingredients_count={ing_count} (<4)")

        # 4) body length >= 100
        if len(body) >= 100:
            passed.append("body_len_ge100")
        else:
            failed.append("body_len_ge100")
            reasons.append(f"body_len={len(body)} (<100)")

        # 5) ingredients heading present
        (passed if any(k in title or k in body for k in self._heads_ing) else failed).append("has_ing_heading")
        # 6) steps heading present
        (passed if any(k in body for k in self._heads_steps) else failed).append("has_step_heading")

        # 7) step markers >= 3  (MUST)
        steps = self._count_steps(body)
        if steps >= 3:
            passed.append("steps_ge3")
        else:
            failed.append("steps_ge3")
            reasons.append(f"steps_detected={steps} (<3)")

        # 8) list markers exist
        if bool(self._step_re.search(body) or re.search(r"(\n- |\n\* |\n・)", body)):
            passed.append("has_list_markers")
        else:
            failed.append("has_list_markers")

        # 9) at least one image
        if isinstance(images, list) and len(images) > 0:
            passed.append("has_image")
        else:
            failed.append("has_image")

        # 10) structured data flag
        (passed if structured else failed).append("has_structured_data")

        score = len(passed)
        status = "ok" if score >= self.threshold else "ng"

        # MUST override
        if ing_count < 4 or steps < 3:
            status = "ng"
            reasons.append("must_fail: ingredients<4 or steps<3")

        return {
            "status": status,
            "score": score,
            "passed": passed,
            "failed": failed,
            "reasons": reasons,
        }
