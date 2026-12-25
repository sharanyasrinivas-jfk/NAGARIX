"""Character-trigram Naive Bayes, trained on a tiny SYNTHETIC set, plus an image difference hash."""
import math
from collections import Counter

TRAIN = {
 "pothole": ["pothole on the main road", "deep hole in the street", "road is broken and cracked", "bikes skid on damaged asphalt", "सड़क पर गड्ढा है", "सड़क टूटी हुई है"],
 "garbage": ["garbage piled near market", "trash not collected for days", "people dumping waste here", "overflowing dustbin smells bad", "कचरा जमा है", "कूड़ा नहीं उठाया गया"],
 "water": ["water pipe is leaking", "drain is blocked and overflowing", "sewage water on footpath", "burst pipeline flooding lane", "पानी का पाइप लीक", "नाली जाम है"],
 "streetlight": ["streetlight not working", "lamp post is dark at night", "broken light pole", "no lights on our lane", "स्ट्रीट लाइट खराब है", "रात में बत्ती बंद"],
}

def grams(t):
    t = f" {t.lower()} "
    return [t[i:i+3] for i in range(len(t) - 2)]

MODEL = {k: Counter(g for s in v for g in grams(s)) for k, v in TRAIN.items()}
VOCAB = set().union(*MODEL.values())

def classify(text):
    seen = [g for g in grams(text) if g in VOCAB]
    if len(seen) < 0.35 * len(grams(text)):
        return "other"
    def logp(k):
        total = sum(MODEL[k].values()) + len(VOCAB)
        return sum(math.log((MODEL[k][g] + 1) / total) for g in seen)
    return max(MODEL, key=logp)

def dhash(img):
    p = img.convert("L").resize((9, 8)).tobytes()
    return "".join("1" if p[r*9+c] > p[r*9+c+1] else "0" for r in range(8) for c in range(8))

def similar(a, b):
    # flat images carry no signal
    return "1" in a and sum(x != y for x, y in zip(a, b)) <= 6
