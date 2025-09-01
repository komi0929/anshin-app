# api/app/gates/safety.py
import re
from typing import Dict, List, Tuple

class SafetyGate:
    """
    SafetyGate 3.0（最小ユニット）
    - AND semantics for allergens
    - Derived vocabulary (JP/EN)
    - Per-allergen affirmative cues (+1), ambiguous cues (-1)
    - "〜風" NG policy (configurable)
    """

    DEFAULT_POLICY = {
        "style_ng": True,                               # 〜風 を NG とするか
        "style_ng_terms": ["ケーキ", "パン", "ドーナツ", "クッキー"],
        "window": 10,                                   # 否定/曖昧/肯定判定の近傍ウィンドウ（文字）
    }

    def __init__(self, dict_version: str = "safety_3_0_28allergens_20250829.01", policy: Dict = None):
        self.dict_version = dict_version
        self.policy = {**self.DEFAULT_POLICY, **(policy or {})}

        # ── 派生語辞書 ───────────────────────────────────
        # ※ flour は「小麦以外の粉」もあるため入れるが、後段で非小麦文脈なら無効化する
        self._derived: Dict[str, List[str]] = {
            "wheat": ["小麦", "小麦粉", "薄力粉", "強力粉", "中力粉", "天ぷら粉", "パン粉",
                      "グルテン", "wheat", "wheat flour", "gluten", "flour"],
            "egg":   ["卵", "たまご", "全卵", "卵黄", "卵白", "egg", "eggs", "yolk", "egg white"],
            "milk":  ["乳", "牛乳", "ミルク", "バター", "生クリーム", "クリーム", "チーズ", "乳製品",
                      "milk", "butter", "cream", "cheese", "whey", "dairy"],
        }

        # ── アレルゲン別の肯定（安全）表現 ───────────────
        self._affirm_by_allergen: Dict[str, List[str]] = {
            "wheat": ["グルテンフリー", "小麦不使用", "小麦なし", "小麦抜き",
                      "wheat-free", "gluten-free", "wheat free", "gluten free"],
            "egg":   ["卵不使用", "卵なし", "卵抜き", "egg-free", "egg free"],
            "milk":  ["乳不使用", "乳成分不使用", "ミルク不使用",
                      "dairy-free", "milk-free", "lactose-free", "dairy free", "milk free", "lactose free"],
        }

        # 曖昧表現（共通）
        self._ambiguous_words = ["可能", "場合", "ことも", "代用", "代替",
                                 "optional", "can", "could", "may", "でも", "も可"]

        # “〜風◯◯ / ◯◯風〜” の検出
        style_terms = "|".join(map(re.escape, self.policy["style_ng_terms"]))
        self._style_re = re.compile(rf"(?:風.*?(?:{style_terms})|(?:{style_terms}).*?風)", re.IGNORECASE)

        # 非小麦粉キーワード（flour 近傍にあれば “小麦扱い”を無効化）
        self._non_wheat_flours = [
            "rice flour", "rice-flour", "米粉",
            "buckwheat", "そば粉",
            "corn flour", "コーンフラワー", "コーングリッツ", "cornmeal",
            "almond flour", "アーモンドプードル", "アーモンドフラワー",
            "oat flour", "オートミール粉", "oatmeal",
            "soy flour", "大豆粉",
            "tapioca", "タピオカ粉",
            "potato starch", "片栗粉",
        ]

    # ── ユーティリティ ─────────────────────────────
    def parse_allergens(self, csv: str) -> List[str]:
        return [a.strip().lower() for a in (csv or "").split(",") if a.strip()]

    def derived_tokens(self, allergen: str) -> List[str]:
        return self._derived.get(allergen.lower(), [allergen.lower()])

    def _find_mentions(self, text: str, token: str) -> List[Tuple[int, int]]:
        """ケースインセンシティブで部分一致位置を返す。"""
        text_l = (text or "").lower()
        token_l = (token or "").lower()
        mentions: List[Tuple[int, int]] = []
        idx = 0
        while True:
            idx = text_l.find(token_l, idx)
            if idx == -1:
                break
            mentions.append((idx, idx + len(token_l)))
            idx += len(token_l)
        return mentions

    def _cut_window(self, text: str, pos: Tuple[int, int], window: int) -> str:
        s, e = pos
        l = max(0, s - window)
        r = min(len(text), e + window)
        # ハイフンはスペース扱いに正規化（"rice-flour" → "rice flour"）
        return (text or "")[l:r].lower().replace("-", " ")

    def _style_ng(self, text: str) -> bool:
        return bool(self._style_re.search(text or ""))

    def _affirm_about(self, allergen: str, segment: str) -> bool:
        """肯定（安全）表現が “そのアレルゲン” に向いているか。"""
        words = self._affirm_by_allergen.get(allergen.lower(), [])
        return any(w.lower() in segment for w in words)

    def _non_wheat_context(self, segment: str) -> bool:
        """flour の近傍が非小麦粉を示す場合 True。"""
        # 小麦系が同窓にあれば非小麦扱いしない
        if ("wheat" in segment) or ("小麦" in segment) or ("グルテン" in segment):
            return False
        return any(k in segment for k in self._non_wheat_flours)

    # ── メイン判定 ───────────────────────────────────
    def evaluate_text(self, text: str, allergens: List[str]) -> Dict:
        txt = text or ""
        window = int(self.policy.get("window", 10))

        overall_hits: List[str] = []
        reasons: List[str] = []
        affirmative_hits = 0
        ambiguous_hits = 0

        if self._style_ng(txt):
            reasons.append("style_ng: 〜風の表現を検出")

        # AND セマンティクス（全指定アレルゲンを同時回避）
        for allergen in allergens:
            tokens = self.derived_tokens(allergen)
            allergen_hit = False
            for token in tokens:
                for pos in self._find_mentions(txt, token):
                    seg = self._cut_window(txt, pos, window)

                    # flour は非小麦粉の文脈ならスキップ
                    if token == "flour" and self._non_wheat_context(seg):
                        continue

                    # アレルゲン別の安全表現
                    affirmative = self._affirm_about(allergen, seg)
                    # 曖昧
                    if any(w in seg for w in self._ambiguous_words):
                        ambiguous_hits += 1
                        reasons.append(f"ambiguous(-1): {token} 周辺に曖昧表現")

                    if affirmative:
                        affirmative_hits += 1
                        reasons.append(f"affirm(+1): {token} 周辺に {allergen} の安全表現")
                    else:
                        allergen_hit = True
                        overall_hits.append(token)

            if allergen_hit:
                reasons.append(f"hit_allergen: {allergen}")

        # スコア（暫定）
        score = 0.5
        if affirmative_hits > 0: score += 0.5
        if ambiguous_hits  > 0: score -= 0.5
        if overall_hits:       score -= 0.5
        if any(r.startswith("style_ng") for r in reasons): score -= 0.5
        score = max(0.0, min(1.0, score))

        status = "ok"
        if overall_hits or (ambiguous_hits > 0 and score < 0.5) or any(r.startswith("style_ng") for r in reasons):
            status = "ng"

        return {
            "status": status,
            "confidence": round(score, 3),
            "hit_allergens": list(dict.fromkeys(overall_hits)),
            "reasons": reasons,
        }

    def evaluate_candidate(self, candidate: Dict, allergens: List[str]) -> Dict:
        parts: List[str] = []
        if candidate.get("title"): parts.append(candidate["title"])
        ing = candidate.get("ingredients")
        if isinstance(ing, list): parts.append(" / ".join(map(str, ing)))
        elif isinstance(ing, str): parts.append(ing)
        if candidate.get("body"): parts.append(candidate["body"])
        return self.evaluate_text("\n".join(parts), allergens)
