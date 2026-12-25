"""Held-out smoke evaluation. Synthetic sentences; not evidence of real-world accuracy."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from backend.app.ml import classify

TEST = {
 "pothole": ["big crater in the road", "asphalt damaged near school", "सड़क में बड़ा गड्ढा"],
 "garbage": ["rubbish heap beside the park", "waste not picked up", "गली में कचरा पड़ा है"],
 "water": ["leaking pipe near my house", "blocked drain overflowing", "नाली का पानी सड़क पर"],
 "streetlight": ["street lamp is broken", "light pole not working", "गली की लाइट बंद है"],
 "other": ["stray dogs chasing children", "loud music at midnight", "illegal parking at gate"],
}
pairs = [(k, classify(s)) for k, v in TEST.items() for s in v]
print("| class | precision | recall | F1 |\n|---|---|---|---|")
for k in TEST:
    tp = sum(a == b == k for a, b in pairs)
    p = tp / max(sum(b == k for _, b in pairs), 1)
    r = tp / len(TEST[k])
    print(f"| {k} | {p:.2f} | {r:.2f} | {2*p*r/(p+r) if p+r else 0:.2f} |")
print(f"\nAccuracy: {sum(a == b for a, b in pairs)}/{len(pairs)}")
