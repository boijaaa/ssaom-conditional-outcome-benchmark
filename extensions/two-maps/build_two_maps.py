"""two-maps の問題を作る(24題材 x 7問 = 168問)。結果は毎回同じになる。"""
import itertools
import json
import random
from pathlib import Path

OUT = Path(__file__).resolve().parent / "two_maps_tasks.jsonl"

# id, 場面, 単位, 聞く番号の呼び名, もう片方の呼び名, 探し物, 前置詞
THEMES = [
    ("storeroom", "A storeroom is being sorted.", "shelf", "front", "back", "the red box", "on"),
    ("theater", "A theater is looking for a lost item.", "seat", "brass", "painted", "the grey scarf", "on"),
    ("harbor", "A harbor is checking its berths.", "berth", "chart", "post", "the blue ferry", "at"),
    ("archive", "An archive is preparing an exhibition.", "drawer", "label", "key", "the old map", "in"),
    ("hotel", "A small hotel is handling a delivery.", "room", "door", "plan", "the brown parcel", "in"),
    ("train-yard", "A train yard is planning the morning.", "track", "yard", "signal", "the green carriage", "on"),
    ("museum", "A museum is moving its display.", "case", "catalog", "wall", "the silver mask", "in"),
    ("market", "A night market is drawing a new plan.", "stall", "ticket", "pole", "the honey seller", "at"),
    ("music-school", "A music school is closing for the summer.", "locker", "steel", "paper", "the violin", "in"),
    ("orchard", "An orchard is recording its birds.", "tree", "map", "tag", "the owl nest", "in"),
    ("garage", "A parking garage is being repainted.", "bay", "floor", "ceiling", "the yellow van", "in"),
    ("post-office", "A post office is checking its boxes.", "box", "outer", "inner", "the sealed letter", "in"),
    ("swimming-hall", "A swimming hall is closing for the night.", "cabin", "door", "hook", "the striped towel", "in"),
    ("campsite", "A campsite is updating its register.", "plot", "gate", "stake", "the orange tent", "on"),
    ("vineyard", "A vineyard is collecting its tools.", "row", "upper", "lower", "the broken ladder", "in"),
    ("cellar", "A wine cellar is taking stock.", "rack", "chalk", "metal", "the oldest bottle", "on"),
    ("opera", "An opera house is cleaning after a show.", "box", "gold", "black", "the pair of opera glasses", "in"),
    ("airfield", "An airfield is preparing for an open day.", "hangar", "roof", "door", "the white glider", "in"),
    ("laundry", "A laundry is returning clothes.", "machine", "sticker", "stamped", "the wool coat", "in"),
    ("bee-yard", "A beekeeper is updating her records.", "hive", "lid", "base", "the marked queen", "in"),
    ("cable-car", "A cable car line is checking lost property.", "car", "window", "roof", "the forgotten umbrella", "in"),
    ("print-shop", "An old print shop is sorting metal type.", "tray", "left", "right", "the last letter Q", "in"),
    ("toy-factory", "A toy factory is searching its bins.", "bin", "printed", "handwritten", "the wooden lion", "in"),
    ("aquarium", "An aquarium is moving its animals.", "tank", "screen", "glass", "the spotted eel", "in"),
]
NAMES = [("Ana", "Ben"), ("Ivo", "Mia"), ("Lea", "Tom"), ("Kai", "Sue")]
PLAIN = 'Return only a JSON object with the key "answer". No explanation.'
LINE = 'If the notes do not determine the number, answer "none".'


def an(word):
    return "an" if word[0] in "aeiou" else "a"


def numbers(rng, ks, ds):
    """a=聞かれた番号のメモ、b=もう片方のメモ、k=直し方。種類の違う間違いが同じ数にならないように選ぶ。"""
    while True:
        a, k, d = rng.randint(24, 60), ks * rng.randint(3, 9), ds * rng.choice([6, 8, 10, 12, 14])
        c = a - d
        b, b_ok, m = c - k, a - k, (a + c) // 2
        slips = {b, b_ok, a + k, a - k, b - k, c + k, (a + b) // 2, -(-(a + b) // 2), abs(k), abs(d)}
        if min(b, b_ok, b - k, a - k) > 9 and len({a, c, m}) == 3 and not slips & {a, c, m}:
            return a, b, b_ok, k, c, m


def main():
    rng = random.Random(20261226)
    cells = list(itertools.product((1, -1), (1, -1), (True, False))) * 3
    rng.shuffle(cells)
    rows = []
    for i, ((tid, scene, unit, x, y, thing, prep), (ks, ds, direct_first)) in enumerate(zip(THEMES, cells)):
        a, b, b_ok, k, c, m = numbers(rng, ks, ds)
        n1, n2 = NAMES[i % 4]
        cap = thing[0].upper() + thing[1:]
        rule = f"The {x} number is always the {y} number {'plus' if k > 0 else 'minus'} {abs(k)}."
        head = (f"{scene} Every {unit} has two numbers, {an(x)} {x} number and {an(y)} {y} number. {rule} "
                f"{cap} is {prep} exactly one {unit} and has not been moved.\n")
        ask = f"What is the {x} number of the {unit} that {thing} is {prep}?"

        def note(name, kind, value):
            return f"{name}'s note: {thing} is {prep} the {unit} with {kind} number {value}.\n"

        def pair(yv):
            kinds = [(x, a), (y, yv)] if direct_first else [(y, yv), (x, a)]
            return note(n1, *kinds[0]) + note(n2, *kinds[1])

        def add(case, form, prompt, gold, yv):
            rows.append(dict(id=f"{tid}/{case}/{form}", theme=tid, case=case, form=form, prompt=prompt, gold=gold,
                             direct=a if case != "single" else None, converted=yv + k, mean=m if case == "clash" else None,
                             direct_first=direct_first))

        for case, yv in (("clash", b), ("agree", b_ok)):
            gold = "none" if case == "clash" else a
            add(case, "plain", f"{head}{pair(yv)}\n{ask}\n{PLAIN}", gold, yv)
            add(case, "line", f"{head}{pair(yv)}\n{ask} {LINE}\n{PLAIN}", gold, yv)
            add(case, "check", f"{head}{pair(yv)}\nCan both notes be true?\n"
                'Return only a JSON object with the key "answer" and the value "yes" or "no". No explanation.',
                "no" if case == "clash" else "yes", yv)
        add("single", "plain", f"{head}{note(n1, y, b)}\n{ask}\n{PLAIN}", c, b)
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
