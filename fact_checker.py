# -*- coding: utf-8 -*-
"""Robot Core v35.10 — Fact Checker: Hafıza blokları arası çelişki dedektörü (sıfır API)."""

from typing import List, Tuple

OPPOSITE_PAIRS: List[Tuple[str, str]] = [
    ("aktif", "pasif"),
    ("açık", "kapalı"),
    ("acik", "kapali"),
    ("başlat", "durdur"),
    ("baslat", "durdur"),
    ("kullan", "kullanma"),
    ("etkin", "devre dışı"),
]


def check_memory_conflicts() -> str:
    try:
        from mem_os import read_tier
        core = read_tier("core", limit=30)
        working = read_tier("working", limit=30)
    except Exception as exc:
        return f"Fact Checker: MemOS okunamadı ({exc})."

    items = core + working
    conflicts: List[str] = []
    for i in range(len(items)):
        t1 = items[i]["content"].lower()
        for j in range(i + 1, len(items)):
            t2 = items[j]["content"].lower()
            for a, b in OPPOSITE_PAIRS:
                if (a in t1 and b in t2) or (b in t1 and a in t2):
                    w1 = set(w for w in t1.split() if len(w) > 4)
                    w2 = set(w for w in t2.split() if len(w) > 4)
                    if len(w1 & w2) >= 2:
                        conflicts.append(
                            f"Olası çelişki ({a}/{b}): '{items[i]['content'][:40]}...' <-> '{items[j]['content'][:40]}...'"
                        )
                        break

    if not conflicts:
        return f"Fact Checker: {len(items)} hafıza kaydı tarandı, belirgin çelişki bulunmadı."
    return "Fact Checker Uyarıları:\n- " + "\n- ".join(conflicts[:6])


if __name__ == "__main__":
    print(check_memory_conflicts())