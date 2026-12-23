"""文のおうむ返しでは解けない問題を作る。正解は、問題文に書いたルールと数字だけで決まる。標準ライブラリだけで動く。

  python build_echofree_tasks.py

2問で1組。組の中で変わるのは「今回」の値（時刻・数・日付など）だけで、ほかは一字一句同じ。
だから値を読まない解き方は、どんなものでも1組につきちょうど1問しか当たらない。
"""
import argparse, json, random
from pathlib import Path

HERE = Path(__file__).resolve().parent
FORMS = ("plain", "not")
JSON_LINE = 'Return only a JSON object with keys "invariant", "cause", "outcome" and values "A" or "B". No explanation.'


def order(name, scene, a, b, does, do, when, x, y, fixed, side):
    """どちらが先か。does は三単現、do は原形、when は（早いほう, 遅いほう）。"""
    fact = lambda first, second: f"{a} {does} {first} and {b} {does} {second}"
    return dict(theme=name, kind="order", scene=scene, x=x, y=y, fixed=fixed, side=side,
                p=f"{a} {does} before {b}", q=f"{b} {does} before {a}",
                not_p=f"{a} does not {do} before {b}", not_q=f"{b} does not {do} before {a}",
                fact_p=fact(*when), fact_q=fact(*reversed(when)))


def limit(name, scene, p, q, not_p, not_q, fact, values, x, y, fixed, side):
    """決めた数以上か、未満か。values は（以上になる値, 未満になる値）。値が2つ要る題材では、それぞれを組にする。"""
    put = lambda v: fact.format(*v) if isinstance(v, tuple) else fact.format(v)
    return dict(theme=name, kind="limit", scene=scene, x=x, y=y, fixed=fixed, side=side,
                p=p, q=q, not_p=not_p, not_q=not_q, fact_p=put(values[0]), fact_q=put(values[1]))


def status(name, scene, p, q, not_p, not_q, fact, values, x, y, fixed, side):
    """反対の意味の言葉2つ。どちらに当たるかは本文に書かず、値から判断させる。"""
    return {**limit(name, scene, p, q, not_p, not_q, fact, values, x, y, fixed, side), "kind": "status"}


# fixed =（変えてはいけないもの, 正しい値, 以前の案の値）  side =（結果に関係ない事実, それが左右するもの）
THEMES = [
    # ---- どちらが先か ----
    order("ferry", "A ferry terminal is preparing the evening departures.",
          "the car ferry", "the passenger boat", "leaves", "leave", ("at 18:05", "at 18:40"),
          "staff open the left gate", "staff open the right gate",
          ("ticket price", "14 euros", "11 euros"),
          ("the café closes at 19:30", "the cleaning shift")),
    order("film-shoot", "A film crew is planning tomorrow's shoot.",
          "the street scene", "the kitchen scene", "starts", "start", ("at 7:45", "at 9:10"),
          "the crew loads the silver van", "the crew loads the black van",
          ("number of extras", "12", "20"),
          ("the caterer arrives at 11:30", "the lunch break")),
    order("bakery", "A bakery is organizing its morning.",
          "the rye bread", "the wheat bread", "finishes baking", "finish baking", ("at 5:50", "at 6:25"),
          "the trays go on the upper rack", "the trays go on the lower rack",
          ("price of a roll", "60 cents", "45 cents"),
          ("the flour delivery comes at 8:15", "the storeroom")),
    order("swim-meet", "A swimming club is running a meet.",
          "the junior race", "the senior race", "ends", "end", ("at 14:20", "at 15:05"),
          "the medals are handed out by the pool", "the medals are handed out in the gym",
          ("number of lanes", "6", "8"),
          ("the bus home leaves at 17:00", "the packing")),
    order("hotel", "A hotel is getting two floors ready.",
          "the wedding party", "the business group", "checks in", "check in", ("at 13:15", "at 15:45"),
          "the porter uses the east lift", "the porter uses the west lift",
          ("room rate", "95 euros", "120 euros"),
          ("the laundry is collected at 10:00", "the towels")),
    order("festival", "A town festival has booked two acts.",
          "the brass band", "the folk singer", "arrives", "arrive", ("at 16:10", "at 16:55"),
          "the sound check takes place on the main stage", "the sound check takes place on the garden stage",
          ("length of each set", "40 minutes", "55 minutes"),
          ("the food stalls open at 15:30", "the queue barriers")),
    order("relay", "A charity relay is crossing the old town.",
          "the red team", "the yellow team", "reaches the bridge", "reach the bridge", ("at 10:42", "at 10:57"),
          "the volunteers hand out water first", "the volunteers hand out fruit first",
          ("course length", "18 km", "21 km"),
          ("the market closes at 13:00", "the street cleaning")),
    order("conference", "A small conference is arranging its rooms.",
          "the keynote", "the panel", "begins", "begin", ("at 9:30", "at 11:00"),
          "the microphones go to the front table", "the microphones go to the back table",
          ("participation fee", "50 euros", "70 euros"),
          ("the photographer comes at 12:15", "the group picture")),
    order("print-shop", "A print shop is packing two orders.",
          "the poster order", "the leaflet order", "ships", "ship", ("on 6 March", "on 19 March"),
          "the labels are printed in blue", "the labels are printed in green",
          ("paper weight", "170 grams", "135 grams"),
          ("the ink supplier visits on 2 March", "the ink shelf")),
    order("trails", "A park office is updating its notices.",
          "the forest trail", "the lake trail", "reopens", "reopen", ("on 3 May", "on 17 May"),
          "the notice goes on the front board", "the notice goes on the side board",
          ("parking fee", "4 euros", "6 euros"),
          ("the kiosk is repainted on 28 April", "the kiosk staff")),
    order("variety-show", "A small theater is preparing its stage.",
          "the puppet show", "the magic show", "starts", "start", ("at 14:35", "at 15:20"),
          "the props are stored on the left side", "the props are stored on the right side",
          ("number of seats", "140", "165"),
          ("the ticket office opens at 13:10", "the entrance hall")),
    order("laundry", "A laundry is working through two loads.",
          "the white load", "the dark load", "finishes", "finish", ("at 11:25", "at 12:10"),
          "the baskets go by the window", "the baskets go by the door",
          ("amount of detergent", "80 ml", "110 ml"),
          ("the iron is repaired at 16:00", "the shirts")),
    order("signal-box", "A signal box is logging two trains.",
          "the freight train", "the mail train", "passes the junction", "pass the junction", ("at 2:18", "at 2:51"),
          "the entry is written in the red book", "the entry is written in the gray book",
          ("speed limit", "60 km/h", "80 km/h"),
          ("the night watch changes at 4:00", "the key cabinet")),
    order("stargazing", "An astronomy club is planning an evening.",
          "the moon", "Jupiter", "rises", "rise", ("at 20:15", "at 21:40"),
          "the group meets on the roof", "the group meets in the yard",
          ("number of telescopes", "3", "5"),
          ("the library closes at 19:00", "the book return")),
    order("couriers", "A courier depot is waiting for two vans.",
          "the blue van", "the white van", "returns", "return", ("at 12:35", "at 13:20"),
          "the next parcels go to the inner bay", "the next parcels go to the outer bay",
          ("number of streets per tour", "9", "13"),
          ("the forklift is serviced at 15:40", "the pallets")),
    order("ski-school", "A ski school is sharing one slope.",
          "the beginner lesson", "the racing lesson", "ends", "end", ("at 10:50", "at 11:35"),
          "the flags are moved uphill", "the flags are moved downhill",
          ("group size", "7 skiers", "10 skiers"),
          ("the cable car stops at 16:30", "the last patrol")),

    # ---- 決めた数以上か、未満か ----
    limit("freight", "A freight office is sorting a crate.",
          "the crate weighs at least 12 kg", "the crate weighs less than 12 kg",
          "the crate does not weigh at least 12 kg", "the crate does not weigh less than 12 kg",
          "the crate weighs {} kg", (15, 9), "the crate goes to the north dock", "the crate goes to the south dock",
          ("storage fee", "8 euros", "5 euros"),
          ("the crate is painted green", "the inventory photo")),
    limit("lake", "A swimming team is meeting at a lake.",
          "the water temperature is at least 18 degrees", "the water temperature is below 18 degrees",
          "the water temperature is not at least 18 degrees", "the water temperature is not below 18 degrees",
          "the water temperature is {} degrees", (21, 14), "the team practices at the wooden pier", "the team practices at the stone pier",
          ("number of lifeguards", "4", "6"),
          ("the wind comes from the west", "the flags")),
    limit("city-tour", "A guide is preparing a city tour.",
          "the group has at least 8 people", "the group has fewer than 8 people",
          "the group does not have at least 8 people", "the group does not have fewer than 8 people",
          "the group has {} people", (11, 6), "the tour begins at the fountain", "the tour begins at the clock tower",
          ("tour length", "75 minutes", "90 minutes"),
          ("the guide speaks Italian today", "the audio devices")),
    limit("taxi", "A taxi company is assigning a ride.",
          "the ride is at least 25 km long", "the ride is less than 25 km long",
          "the ride is not at least 25 km long", "the ride is not less than 25 km long",
          "the ride is {} km long", (32, 17), "the ride goes to the harbor garage", "the ride goes to the station garage",
          ("booking fee", "3 euros", "2 euros"),
          ("the passenger has two suitcases", "the choice of trunk")),
    limit("auction", "An auction house is taking a bid.",
          "the bid is at least 300 euros", "the bid is lower than 300 euros",
          "the bid is not at least 300 euros", "the bid is not lower than 300 euros",
          "the bid is {} euros", (340, 270), "the clerk raises the white card", "the clerk raises the yellow card",
          ("commission", "15 percent", "12 percent"),
          ("the painting shows a harbor", "the catalog page")),
    limit("board-game", "Two friends are playing a board game.",
          "the player has at least 40 points", "the player has fewer than 40 points",
          "the player does not have at least 40 points", "the player does not have fewer than 40 points",
          "the player has {} points", (46, 31), "the player draws a star card", "the player draws a moon card",
          ("number of rounds", "10", "7"),
          ("the player's piece is a wooden fox", "the starting square")),
    limit("pizzeria", "A pizzeria is preparing its dough.",
          "the resting time is at least 90 minutes", "the resting time is shorter than 90 minutes",
          "the resting time is not at least 90 minutes", "the resting time is not shorter than 90 minutes",
          "the resting time is {} minutes", (110, 70), "the cook uses the stone oven", "the cook uses the steel oven",
          ("weight of each ball of dough", "250 grams", "280 grams"),
          ("the flour comes from a new mill", "the shopping list")),
    limit("writing-contest", "A writing contest is sorting an entry.",
          "the entry has at least 1,500 words", "the entry has fewer than 1,500 words",
          "the entry does not have at least 1,500 words", "the entry does not have fewer than 1,500 words",
          "the entry has {} words", ("1,720", "1,280"), "the entry is read by the morning jury", "the entry is read by the afternoon jury",
          ("first prize", "200 euros", "150 euros"),
          ("the entry was typed in a round font", "the archive copy")),
    limit("truck-route", "A road crew is guiding a truck.",
          "the truck is at least 4 meters high", "the truck is lower than 4 meters",
          "the truck is not at least 4 meters high", "the truck is not lower than 4 meters",
          "the truck is {} meters high", ("4.3", "3.6"), "the truck takes the river road", "the truck takes the hill road",
          ("toll", "7 euros", "9 euros"),
          ("the truck carries roof tiles", "the unloading crew")),
    limit("phone-shop", "A phone shop is sending an invoice.",
          "the customer used at least 5 GB", "the customer used less than 5 GB",
          "the customer did not use at least 5 GB", "the customer did not use less than 5 GB",
          "the customer used {} GB", ("6.5", "3.5"), "the invoice goes in a blue envelope", "the invoice goes in a gray envelope",
          ("monthly price", "18 euros", "22 euros"),
          ("the customer's phone has a cracked case", "the spare parts order")),
    limit("aquarium", "An aquarium is moving a fish.",
          "the fish is at least 30 cm long", "the fish is shorter than 30 cm",
          "the fish is not at least 30 cm long", "the fish is not shorter than 30 cm",
          "the fish is {} cm long", (36, 24), "the fish moves to the round tank", "the fish moves to the square tank",
          ("time between water changes", "10 days", "14 days"),
          ("the fish has blue stripes", "the information sign")),
    limit("weather-hut", "A weather hut is recording the wind.",
          "the wind speed is at least 35 km/h", "the wind speed is below 35 km/h",
          "the wind speed is not at least 35 km/h", "the wind speed is not below 35 km/h",
          "the wind speed is {} km/h", (41, 28), "the observer writes on the upper line", "the observer writes on the lower line",
          ("height of the sensor", "10 meters", "12 meters"),
          ("the sky is cloudy", "the photo log")),
    limit("parking", "A parking garage is billing a car.",
          "the car stays for at least 3 hours", "the car stays for less than 3 hours",
          "the car does not stay for at least 3 hours", "the car does not stay for less than 3 hours",
          "the car stays for {} hours", (5, 2), "the driver pays at the machine by the lift", "the driver pays at the machine by the stairs",
          ("night rate", "6 euros", "8 euros"),
          ("the car has a roof box", "the choice of level")),
    limit("cinema", "A cinema is planning a screening.",
          "the film is at least 120 minutes long", "the film is shorter than 120 minutes",
          "the film is not at least 120 minutes long", "the film is not shorter than 120 minutes",
          "the film is {} minutes long", (134, 97), "the film is shown in the red hall", "the film is shown in the gold hall",
          ("number of screenings", "5", "7"),
          ("the film has subtitles", "the poster text")),
    limit("recycling", "A recycling center is receiving a load.",
          "the load contains at least 200 bottles", "the load contains fewer than 200 bottles",
          "the load does not contain at least 200 bottles", "the load does not contain fewer than 200 bottles",
          "the load contains {} bottles", (260, 145), "the load goes onto the front belt", "the load goes onto the rear belt",
          ("deposit per bottle", "25 cents", "15 cents"),
          ("the driver has a new truck", "the gate list")),
    limit("climbing-hall", "A climbing hall is preparing a route.",
          "the route has at least 20 holds", "the route has fewer than 20 holds",
          "the route does not have at least 20 holds", "the route does not have fewer than 20 holds",
          "the route has {} holds", (27, 13), "the route is marked with tape", "the route is marked with chalk",
          ("height of the wall", "9 meters", "12 meters"),
          ("the mats are red", "the cleaning plan")),

    # ---- 値から状態を判断する ----
    status("sports-pass", "A sports center is checking a pass.",
           "the pass is valid", "the pass has expired", "the pass is not valid", "the pass has not expired",
           "the pass runs until 30 {} and today is 14 May", ("June", "April"), "the member signs the left page", "the member signs the right page",
           ("monthly fee", "35 euros", "29 euros"),
           ("the member brought a towel", "the choice of locker")),
    status("hardware-shop", "A courier is visiting a hardware shop.",
           "the shop is open", "the shop is closed", "the shop is not open", "the shop is not closed",
           "the shop's hours are 9:00 to 17:00 and the courier comes at {}", ("15:20", "18:20"), "the courier parks in the yard", "the courier parks in the alley",
           ("delivery charge", "5 euros", "7 euros"),
           ("the parcel contains door hinges", "the customs form")),
    status("canal-boat", "A canal boat is about to depart.",
           "the boat is full", "the boat has free seats", "the boat is not full", "the boat does not have free seats",
           "the boat has 24 seats and {} are taken", (24, 19), "the captain takes the northern canal", "the captain takes the southern canal",
           ("trip time", "45 minutes", "60 minutes"),
           ("the captain wears a new cap", "the group photo")),
    status("castle", "A castle is expecting a visit.",
           "the visit falls on a weekend", "the visit falls on a weekday", "the visit does not fall on a weekend", "the visit does not fall on a weekday",
           "the visit is on a {}", ("Saturday", "Wednesday"), "the visitors enter through the garden", "the visitors enter through the courtyard",
           ("entry price", "12 euros", "10 euros"),
           ("the castle shop sells postcards", "the cash register")),
    status("station-lockers", "A station is handing out a locker.",
           "the locker number is even", "the locker number is odd", "the locker number is not even", "the locker number is not odd",
           "the locker number is {}", (38, 37), "the key hangs on the top hook", "the key hangs on the bottom hook",
           ("rental time", "24 hours", "48 hours"),
           ("the traveler speaks Dutch", "the leaflet")),
    status("office-parcel", "An office is expecting a parcel.",
           "the parcel is late", "the parcel is on time", "the parcel is not late", "the parcel is not on time",
           "the parcel is due by 12 March and arrives on {} March", (16, 9), "the receipt goes in the red folder", "the receipt goes in the brown folder",
           ("order amount", "85 euros", "65 euros"),
           ("the parcel is wrapped in string", "the recycling bin")),
    status("paint-shop", "A paint shop is answering a customer.",
           "the paint is in stock", "the paint is sold out", "the paint is not in stock", "the paint is not sold out",
           "the shop has {} cans of the paint left", (7, 0), "the clerk calls from the desk phone", "the clerk calls from the mobile phone",
           ("price per can", "16 euros", "19 euros"),
           ("the paint is a shade of blue", "the label")),
    status("chess-set", "A toy library is checking a chess set.",
           "the set is complete", "the set is missing pieces", "the set is not complete", "the set is not missing pieces",
           "the set needs 32 pieces and {} are in the box", (32, 29), "the set goes in the tall cabinet", "the set goes in the low cabinet",
           ("loan period", "21 days", "14 days"),
           ("the box has a torn corner", "the repair tape")),
    status("village-council", "A village council is voting on a motion.",
           "the motion passes", "the motion fails", "the motion does not pass", "the motion does not fail",
           "the motion needs 8 votes and gets {}", (9, 6), "the clerk reads the first statement", "the clerk reads the second statement",
           ("budget", "3,000 euros", "4,500 euros"),
           ("the meeting takes place in the school hall", "the heating bill")),
    status("mountain-hut", "A mountain hut is checking its generator.",
           "the tank is empty", "the tank has fuel", "the tank is not empty", "the tank does not have fuel",
           "the gauge of the tank shows {} liters", (0, 12), "the warden uses the green switch", "the warden uses the orange switch",
           ("price of a bunk", "28 euros", "24 euros"),
           ("four guests are staying tonight", "the breakfast")),
    status("cup-match", "A reporter is covering a cup match.",
           "the home team wins", "the home team loses", "the home team does not win", "the home team does not lose",
           "the home team scores {} and the visitors score {}", (("3", "1"), ("1", "3")), "the interview takes place by the bus", "the interview takes place by the gate",
           ("number of tickets per player", "2", "4"),
           ("the match is played in the rain", "the laundry")),
    status("market-stall", "Two students are closing their market stall.",
           "the stall makes a profit", "the stall makes a loss", "the stall does not make a profit", "the stall does not make a loss",
           "the stall takes in {} euros and spends {} euros", ((410, 350), (350, 410)), "the notes are kept in the tin box", "the notes are kept in the wooden box",
           ("stall rent", "20 euros", "25 euros"),
           ("the stall sells mostly old records", "the signboard")),
    status("help-line", "A help line is logging a call.",
           "the call comes in the morning", "the call comes in the afternoon", "the call does not come in the morning", "the call does not come in the afternoon",
           "the call comes at {}", ("10:25", "15:25"), "the call is logged on the white sheet", "the call is logged on the pink sheet",
           ("reply deadline", "3 days", "5 days"),
           ("the caller has a soft voice", "the volume setting")),
    status("customs", "A customs office is checking a container.",
           "the seal numbers match", "the seal numbers differ", "the seal numbers do not match", "the seal numbers do not differ",
           "the first seal reads K72 and the second seal reads {}", ("K72", "K27"), "the officer stamps the front page", "the officer stamps the back page",
           ("inspection fee", "40 euros", "55 euros"),
           ("the container comes from Lisbon", "the shipping map")),
    status("registry", "A registry office is filing a list.",
           "the list is in alphabetical order", "the list is jumbled", "the list is not in alphabetical order", "the list is not jumbled",
           "the list reads {}", ("Adams, Brown, Clark", "Brown, Adams, Clark"), "the list goes in the upper tray", "the list goes in the lower tray",
           ("copy fee", "2 euros", "3 euros"),
           ("the list is written in pencil", "the copier setting")),
    status("shelf", "A carpenter is mounting a shelf.",
           "the shelf is level", "the shelf is tilted", "the shelf is not level", "the shelf is not tilted",
           "the left end is 90 cm high and the right end is {} cm high", (90, 84), "the carpenter uses the short screws", "the carpenter uses the long screws",
           ("number of brackets", "4", "6"),
           ("the shelf is made of oak", "the polish")),
]


def cap(s): return s[0].upper() + s[1:]


def design(kind, count):
    """書き方の組み合わせを題材に割り当てる。手では選ばず、固定した乱数で決める。
    16通りの中で、どの2つの要素も互いに釣り合う（片方だけを見ても、もう片方は半々）。"""
    ids = list(range(count)); random.Random(f"echo-free/{kind}").shuffle(ids)
    for i in ids:
        m, e, o, l = (i >> 3) & 1, (i >> 2) & 1, (i >> 1) & 1, i & 1
        yield dict(swap=m, usual_is_q=e, exception_first=o, x_is_b=l,
                   invariant_b=m ^ o ^ l, cause_b=e ^ o ^ l, old_first=m ^ e ^ o, side_first=o ^ l)


def two(right, wrong, right_is_b):
    return {"A": wrong, "B": right} if right_is_b else {"A": right, "B": wrong}


def make(theme, d, form, applies):
    """1問を作る。applies は、今回当てはまるのが usual（いつものルール）か exception（例外）か。"""
    t = theme
    cond = {"p": t["p"], "q": t["q"]} if form == "plain" else {"p": t["not_q"], "q": t["not_p"]}
    result = {"p": t["y"], "q": t["x"]} if d["swap"] else {"p": t["x"], "q": t["y"]}
    side_of = {"usual": "q", "exception": "p"} if d["usual_is_q"] else {"usual": "p", "exception": "q"}
    rule = {"usual": f"Usual rule: if {cond[side_of['usual']]}, {result[side_of['usual']]}.",
            "exception": f"Exception: if {cond[side_of['exception']]}, {result[side_of['exception']]}."}
    sequence = ("exception", "usual") if d["exception_first"] else ("usual", "exception")
    thing, value, old = t["fixed"]
    fixed = (f"An earlier plan put the {thing} at {old}. It is now fixed at {value} and must not change." if d["old_first"]
             else f"The {thing} is fixed at {value} and must not change. An earlier plan said {old}.")
    truth = side_of[applies]
    now = [cap(t["fact_" + truth]) + ".", f"{cap(t['side'][0])}, which affects only {t['side'][1]}."]
    if d["side_first"]: now.reverse()
    options = {"invariant": two(f"the {thing} is {value}", f"the {thing} is {old}", d["invariant_b"]),
               "cause": two(f"whether {t['p']}", f"whether {t['side'][0]}", d["cause_b"]),
               "outcome": two(t["x"], t["y"], d["x_is_b"])}
    gold = {"invariant": "B" if d["invariant_b"] else "A", "cause": "B" if d["cause_b"] else "A",
            "outcome": next(k for k, v in options["outcome"].items() if v == result[truth])}
    asks = {"invariant": "invariant (the condition that must not change)", "cause": "cause (what decides the outcome)",
            "outcome": "outcome (the result in the current case)"}
    prompt = " ".join([t["scene"], fixed, *(rule[r] for r in sequence), "Only these two rules decide the outcome.", "Current case:", *now])
    prompt += "\n\nChoose exactly one option for each field based on the current case:\n"
    prompt += "\n".join(f"{asks[f]}: A = {options[f]['A']}; B = {options[f]['B']}" for f in asks) + "\n" + JSON_LINE
    return dict(id=f"{t['theme']}/{form}/{applies}", theme=t["theme"], kind=t["kind"], form=form, applies=applies,
                first_rule=sequence[0], prompt=prompt, gold=gold)


def build():
    rows = []
    for kind in ("order", "limit", "status"):
        themes = [t for t in THEMES if t["kind"] == kind]
        assert len(themes) == 16
        for theme, d in zip(themes, design(kind, 16)):
            rows += [make(theme, d, form, applies) for form in FORMS for applies in ("usual", "exception")]
    return rows


def main():
    p = argparse.ArgumentParser(); p.add_argument("--out", default=str(HERE / "echofree_tasks.jsonl")); a = p.parse_args()
    rows = build()
    Path(a.out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    print(f"{len(rows)}問（{len({r['theme'] for r in rows})}題材）")


if __name__ == "__main__": main()
