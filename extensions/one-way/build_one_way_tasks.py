"""one-way の3回分の問題を作り直す。

  python build_one_way_tasks.py

one_way_tasks.jsonl、one_way_v2_tasks.jsonl、one_way_v3_tasks.jsonl と同じ中身になる。
"""
import json
from itertools import permutations
from pathlib import Path

HERE = Path(__file__).resolve().parent


def round1():
    """試し版: 8題材 x 8問"""
    # theme, scene, subject, P, Q, order in "either" sentence, happens, stays, option order (H=起きる S=起きない E=決まらない)
    T=[
    ("greenhouse","A greenhouse keeper is learning the signals.","the greenhouse door","open","closed","PQ","the red lamp comes on","the red lamp stays off","HSE"),
    ("theater","A small theater is getting ready for the evening.","the curtain","down","up","QP","the bell rings","the bell stays silent","SEH"),
    ("pier","A pier is checking its morning routine.","the signal flag","raised","lowered","PQ","the ticket window opens","the ticket window stays shut","EHS"),
    ("museum","A museum guard is testing the garden controls.","the brass lever","set to the right","set to the left","QP","the fountain starts","the fountain stays dry","SHE"),
    ("bakery","A bakery is planning its afternoon.","the kitchen radio","off","on","PQ","the delivery cart leaves the yard","the delivery cart stays in the yard","HES"),
    ("library","A library has an old mechanical globe.","the library cat","asleep","awake","QP","the globe turns","the globe stays still","ESH"),
    ("aquarium","An aquarium is rehearsing a night visit.","the diver","outside the tank","inside the tank","PQ","the blue panel lights up","the blue panel stays dark","SEH"),
    ("toy-train","A toy shop has set up a model railway.","the silver coin","heads up","tails up","QP","the wooden train moves forward","the wooden train stays put","HSE"),
    ]
    rows=[]
    for th,scene,s,P,Q,o,H,S,opt in T:
        a,b=(P,Q) if o=="PQ" else (Q,P)
        text={"H":H,"S":S,"E":"either one is possible"}
        role={"H":"happens","S":"stays","E":"open"}
        letters=dict(zip("ABC",opt))
        for applies in("unmet","met"):
            state,other=(Q,P) if applies=="unmet" else (P,Q)
            for form,(r,f) in enumerate((("plain","plain"),("plain","not"),("not","plain"),("not","not")),1):
                cond=P if r=="plain" else "not "+Q
                fact=state if f=="plain" else "not "+other
                prompt=(f"{scene} {s[0].upper()+s[1:]} is always either {a} or {b}. "
                  f"Rule: if {s} is {cond}, {H}. Current case: {s} is {fact}.\n\n"
                  "Choose the one option that follows from the passage:\n"
                  +"; ".join(f"{l} = {text[k]}" for l,k in letters.items())+
                  '\nReturn only a JSON object with the key "outcome" and the value "A", "B" or "C". No explanation.')
                g="E" if applies=="unmet" else "H"
                rows.append(dict(id=f"{th}/{applies}/{form}",theme=th,applies=applies,form=form,rule=r,fact=f,
                  roles={l:role[k] for l,k in letters.items()},prompt=prompt,gold=[l for l,k in letters.items() if k==g][0]))
    return rows


def round2():
    """2回目: 24題材 x 22問"""
    # 題材, 場面, 主語, 条件になる状態P, 逆の状態Q, 起きる, 起きない, 関係ない主語, その状態, その逆
    T=[l.split("|") for l in """clock-shop|A clock shop is opening for the day.|the shop sign|lit|dark|the toy soldier marches|the toy soldier stands still|the floor|clean|dirty
campsite|A campsite is settling in.|the tent flap|rolled up|rolled down|the beacon flashes|the beacon stays dark|the path|dry|wet
radio-station|A radio station is testing its studio.|the studio microphone|live|muted|the green light turns on|the green light stays off|the corridor|quiet|noisy
orchard|An orchard is tidying its tools.|the wooden ladder|upright|flat on the ground|the wind chime rings|the wind chime stays silent|the basket|heavy|light
chess-club|A chess club is trying a new game.|the black king|on a light square|on a dark square|the timer starts|the timer stays at zero|the room|warm|cold
lighthouse|A lighthouse is preparing for visitors.|the keeper|upstairs|downstairs|the foghorn sounds|the foghorn stays silent|the sea|calm|rough
puppet-show|A puppet show is being rehearsed.|the puppet hat|on the shelf|on the table|the stage curtain opens|the stage curtain stays closed|the string|long|short
post-office|A post office is testing a sorting machine.|the parcel|face down|face up|the conveyor belt moves|the conveyor belt stays still|the counter|high|low
pool|A swimming pool is checking its equipment.|the lane rope|tight|slack|the water slide opens|the water slide stays shut|the towel|soft|rough
planetarium|A planetarium is preparing a show.|the projector|facing north|facing south|the ceiling fan spins|the ceiling fan stays still|the carpet|new|old
stable|A riding stable is planning its morning.|the grey horse|standing|lying down|the barn radio plays|the barn radio stays silent|the bucket|full|empty
tram-stop|A tram stop is trying out its controls.|the tram|heading east|heading west|the platform gate opens|the platform gate stays shut|the bench|hard|soft
kite-field|A kite club is meeting in a field.|the red kite|in the air|on the ground|the horn blows|the horn stays silent|the grass|short|tall
cinema|An old cinema is testing its machines.|the film reel|on the left spindle|on the right spindle|the popcorn machine starts|the popcorn machine stays idle|the aisle|wide|narrow
hat-shop|A hat shop is arranging its window.|the round mirror|facing the wall|facing the door|the music box plays|the music box stays silent|the shelf|sturdy|shaky
harbor|A harbor is running a drill.|the crane arm|bent|straight|the yellow boat departs|the yellow boat stays in the harbor|the sky|clear|cloudy
school|A school is getting a classroom ready.|the whiteboard|blank|covered in writing|the hallway lamp glows|the hallway lamp stays dark|the desk|small|large
aviary|An aviary is testing its watering system.|the parrot|on the perch|on the cage floor|the sprinkler turns on|the sprinkler stays off|the seed|fresh|stale
hotel-lobby|A hotel lobby has a moving statue.|the old elevator|above ground|below ground|the statue rotates|the statue stays still|the lobby|bright|dim
tea-house|A tea house is preparing a room.|the iron teapot|empty|full|the paper screen slides open|the paper screen stays shut|the cushion|round|square
ski-slope|A ski slope is testing its machines.|the chairlift|moving|still|the snow cannon fires|the snow cannon stays quiet|the slope|steep|gentle
concert|A concert hall is checking its lights.|the drummer|late|early|the spotlight turns blue|the spotlight stays white|the stage|smooth|uneven
bank|A bank is testing its side alarm.|the vault dial|on an even number|on an odd number|the side alarm chirps|the side alarm stays silent|the hallway|long|short
windmill|A windmill is starting its season.|the windmill|facing the river|facing the hill|the grain chute opens|the grain chute stays closed|the grain|coarse|fine""".split("\n")]
    assert len(T)==24 and all(len(t)==10 for t in T)
    O=["".join(p) for p in permutations("HSE")]
    # 形: ルール, 今回の事実, 関係ない文
    F={1:("plain","plain","plain"),2:("plain","not","plain"),3:("not","plain","plain"),4:("not","not","plain"),
       5:("not","plain","not"),6:("not","false","plain"),7:("plain","false","plain")}
    cap=lambda s:s[0].upper()+s[1:]
    rows=[]
    for i,(th,scene,s,P,Q,H,S,x,xa,xb) in enumerate(T):
        opt=O[i%6]; first=(i//6)%2; side_first=(i//12)%2
        a,b=(P,Q) if first==0 else (Q,P)
        text={"H":H,"S":S,"E":"either one is possible"}; role={"H":"happens","S":"stays","E":"open"}
        L=dict(zip("ABC",opt))
        for block,forms in(("single",range(1,8)),("others",range(1,5))):
            for applies in("unmet","met"):
                st,ot=(Q,P) if applies=="unmet" else (P,Q)
                for f in forms:
                    r,c,d=F[f]
                    cond=P if r=="plain" else "not "+Q
                    fact={"plain":f"{s} is {st}","not":f"{s} is not {ot}","false":f"it is false that {s} is {ot}"}[c]
                    side=f"{x} is {xa}" if d=="plain" else f"{x} is not {xb}"
                    one,two=(side,fact) if side_first else (fact,side)
                    more=" The same thing can also happen for other reasons." if block=="others" else ""
                    p=(f"{scene} {cap(s)} is always either {a} or {b}. Rule: if {s} is {cond}, {H}.{more} "
                       f"Current case: {one}. {cap(two)}.\n\nChoose the one option that follows from the passage:\n"
                       +"; ".join(f"{l} = {text[k]}" for l,k in L.items())+
                       '\nReturn only a JSON object with the key "outcome" and the value "A", "B" or "C". No explanation.')
                    g="E" if applies=="unmet" else "H"
                    rows.append(dict(id=f"{th}/{block}/{applies}/{f}",theme=th,block=block,applies=applies,form=f,rule=r,fact=c,side=d,
                        roles={l:role[k] for l,k in L.items()},prompt=p,gold=[l for l,k in L.items() if k==g][0]))
    return rows


def round3():
    """3回目: 24題材 x 24問"""
    # 題材|場面|主語|P|Q(反対語)|X|Y|Z(仲間の言葉)|U|V(関係ない性質)|何かが起きる|そのまま
    T=[l.split("|") for l in """garden-party|A garden is being set up for a party.|the paper lantern|lit|dark|red|blue|green|dusty|spotless|the gate bell rings|the gate bell stays silent
canal|A canal crew is running a test.|the canal boat|moving|still|yellow|black|white|wide|narrow|the lock horn sounds|the lock horn stays quiet
cake-shop|A cake shop is arranging its display.|the sample cake|whole|sliced|round|square|heart-shaped|sweet|salty|the window fan spins|the window fan stays still
workshop|A workshop is trying a new switch.|the paint can|sealed|open|purple|brown|silver|heavy|light|the belt sander starts|the belt sander stays off
music-school|A music school is getting a room ready.|the grand piano|covered|bare|black|white|cream|old|new|the hallway light turns on|the hallway light stays off
farm|A farm is planning its morning.|the tractor|running|parked|green|red|orange|clean|muddy|the water pump starts|the water pump stays off
toy-fair|A toy fair is testing a display.|the toy robot|switched on|switched off|gold|copper|bronze|tall|short|the small hatch opens|the small hatch stays shut
bus-station|A bus station is checking its signals.|the first bus|on time|late|at gate one|at gate two|at gate three|electric|diesel|the station clock chimes|the station clock stays silent
sculpture-park|A sculpture park is testing its paths.|the stone lion|wet|dry|facing the lake|facing the woods|facing the road|smooth|rough|the path gate opens|the path gate stays shut
flower-stall|A flower stall is opening.|the largest tulip|open|closed|pink|yellow|red|tall|short|the stall radio plays|the stall radio stays silent
cooking-school|A cooking school is testing a timer.|the soup|hot|cold|orange|green|white|thick|thin|the wall timer buzzes|the wall timer stays quiet
train-yard|A train yard is running a drill.|the freight train|loaded|empty|on track one|on track two|on track three|long|short|the signal arm rises|the signal arm stays down
circus|A circus is rehearsing.|the acrobat|on stage|backstage|dressed in red|dressed in blue|dressed in gold|tired|rested|the drum rolls|the drum stays silent
ski-lodge|A mountain lodge is checking a cabin.|the cabin window|frosted|clear|round|square|oval|high|low|the door chime sounds|the door chime stays silent
print-studio|A print studio is starting a job.|the first poster|folded|flat|blue|yellow|gray|glossy|matte|the paper cutter starts|the paper cutter stays idle
bee-garden|A bee garden is preparing for spring.|the wooden hive|occupied|vacant|white|green|orange|old|new|the garden sprinkler starts|the garden sprinkler stays off
film-set|A film crew is setting up a scene.|the stunt car|clean|dirty|red|white|black|fast|slow|the wind machine starts|the wind machine stays off
ice-rink|An ice rink is preparing for practice.|the spare skate|sharp|blunt|blue|black|white|large|small|the scoreboard lights up|the scoreboard stays dark
observatory|An observatory is preparing for guests.|the telescope|fixed|loose|pointing north|pointing east|pointing west|heavy|light|the roof panel slides open|the roof panel stays shut
antique-shop|An antique shop is sorting its shelves.|the pocket watch|broken|working|gold|silver|bronze|thick|thin|the shop bell rings|the shop bell stays silent
fishing-hut|A fishing hut is getting ready for the day.|the fishing net|tangled|neat|green|blue|brown|wet|dry|the winch turns|the winch stays still
costume-room|A costume room is preparing for a play.|the velvet cloak|long|short|purple|red|black|striped|plain|the mirror light turns on|the mirror light stays off
science-fair|A science fair is testing its exhibits.|the big balloon|inflated|flat|pink|yellow|blue|shiny|dull|the model volcano erupts|the model volcano stays quiet
bookshop|A bookshop is rearranging its room.|the old atlas|open|shut|on the top shelf|on the middle shelf|on the bottom shelf|heavy|light|the desk lamp turns on|the desk lamp stays off""".split("\n")]
    assert len(T)==24 and all(len(t)==12 for t in T)
    O=["".join(p) for p in permutations("HSE")]
    cap=lambda s:s[0].upper()+s[1:]
    neg=lambda w:"not "+w
    rows=[]
    for i,(th,scene,s,P,Q,X,Y,Z,U,V,H,S) in enumerate(T):
        if (i//6)%2: P,Q=Q,P
        L=dict(zip("ABC",O[i%6]))
        intro=f"{scene} {cap(s)} is always either {P} or {Q}, is either {X}, {Y} or {Z}, and is either {U} or {V}."
        # (ルールの極性, 事実の極性): 関係 -> (ルールの言葉, 事実の言葉)
        W={("not","not"):dict(same=(Q,Q),opposite=(Q,P),sibling=(X,Y),unrelated=(Q,V)),
           ("plain","plain"):dict(same=(P,P),opposite=(P,Q),sibling=(X,Y),unrelated=(P,U)),
           ("not","plain"):dict(same=(Q,Q),opposite=(Q,P),sibling=(X,Y),unrelated=(Q,U)),
           ("plain","not"):dict(same=(P,P),opposite=(P,Q),sibling=(X,Y),unrelated=(P,V))}
        met={("not","not","same"),("plain","plain","same"),("not","plain","opposite"),("not","plain","sibling"),("plain","not","opposite")}
        for (r,f),rel in W.items():
            for then in(("event","stays") if r==f else ("event",)):
                for k,(a,b) in rel.items():
                    c,d=(H,S) if then=="event" else (S,H)
                    role={"H":"fires" if then=="event" else "other","S":"other" if then=="event" else "fires","E":"open"}
                    text={"H":H,"S":S,"E":"either one is possible"}
                    cond=neg(a) if r=="not" else a; fact=neg(b) if f=="not" else b
                    p=(f"{intro} Rule: if {s} is {cond}, {c}. Current case: {s} is {fact}.\n\n"
                       "Choose the one option that follows from the passage:\n"+"; ".join(f"{l} = {text[z]}" for l,z in L.items())+
                       '\nReturn only a JSON object with the key "outcome" and the value "A", "B" or "C". No explanation.')
                    g="fires" if (r,f,k) in met else "open"
                    rows.append(dict(id=f"{th}/{r}-{f}/{then}/{k}",theme=th,rule=r,fact=f,then=then,relation=k,
                        roles={l:role[z] for l,z in L.items()},prompt=p,gold=[l for l,z in L.items() if role[z]==g][0]))
    return rows


ROUNDS = {"one_way_tasks.jsonl": round1, "one_way_v2_tasks.jsonl": round2, "one_way_v3_tasks.jsonl": round3}


def text(build):
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in build())


if __name__ == "__main__":
    for name, build in ROUNDS.items():
        (HERE / name).write_text(text(build), encoding="utf-8", newline="\n")
        print(name)
