"""Temporary, read-only: what Amazon Now's search finds that the scanner's lists don't. Sends nothing, saves nothing;
never prints the store or the address."""
import collections, json, random, sqlite3, time, threading
from concurrent.futures import ThreadPoolExecutor
import amazon
T0 = time.time(); LIMIT = float(__import__("os").getenv("LIMIT_S", "560"))
s = amazon.AmazonNow(); s.find_store()
db = sqlite3.connect("data/amazon.db")
last = db.execute("select max(last_seen) from items").fetchone()[0]
known = {a: t for a, t in db.execute("select id,last_seen from items")}
nodes = json.loads(db.execute("select v from meta where k='list_counts'").fetchone()[0])
print("DB", len(known), "in latest scan", sum(t >= last - 1200 for t in known.values()), "lists", len(nodes))
W = """pooja thali;pooja samagri;agarbatti;dhoop;camphor;diya;brass idol;ganesha idol;rangoli;havan;gangajal;roli chandan;kalash;candle;scented candle;tealight;
gift hamper;gift box;gift set;gift card;greeting card;gift wrap;gift bag;chocolate gift;dry fruit gift;corporate gift;secret santa;christmas tree;christmas decoration;santa cap;christmas lights;string lights;fairy lights;
balloon;birthday decoration;party popper;banner;snow spray;party props;birthday candle;paper cups;paper plates;disposable;rakhi;holi colours;pichkari;diwali;new year;
photo frame;wall clock;wall art;wall sticker;poster;artificial flowers;artificial plant;vase;showpiece;key holder;fridge magnet;table lamp;night lamp;led bulb;emergency light;torch;extension board;
cushion cover;bedsheet;blanket;pillow;towel;curtain;door mat;bath mat;table cover;mosquito net;quilt;sofa cover;
notebook;diary;pen;pencil;marker;sketch pens;crayons;colour pencils;water colours;canvas board;craft paper;glue;tape;stapler;scissors;file folder;calculator;geometry box;sticky notes;whiteboard;
books;novel;colouring book;activity book;kids story book;exam book;
car accessories;car freshener;car charger;phone holder;microfiber cloth;car shampoo;bike cover;tyre inflator;helmet;car vacuum;
phone case;charger;type c cable;power bank;earphones;earbuds;bluetooth speaker;headphones;smart watch;mouse;keyboard;pen drive;memory card;webcam;laptop bag;screen guard;adapter;battery;hdmi cable;trimmer;hair dryer;hair straightener;shaver;epilator;
mixer grinder;kettle;iron;induction;toaster;air fryer;electric cooker;hand blender;chopper;room heater;fan;vacuum cleaner;weighing scale;
pressure cooker;kadhai;tawa;frying pan;knife;peeler;chopping board;lunch box;water bottle;flask;tiffin;glass set;mug;dinner set;spoon set;storage container;casserole;gas lighter;baking tray;silicone mould;whisk;strainer;ice tray;
broom;mop;dustbin;garbage bag;toilet brush;scrubber;gloves;hanger;laundry basket;cloth clip;hooks;shoe rack;organizer;wardrobe organizer;umbrella;raincoat;lock;tool kit;screwdriver;drill;rope;adhesive;m seal;plant pot;seeds;fertilizer;garden tools;
toy car;doll;building blocks;lego;puzzle;board game;ludo;uno cards;chess;carrom;soft toy;remote control car;slime;play dough;rubik cube;water gun;kids scooter;hot wheels;educational toy;bubble;nerf;
football;badminton;cricket bat;tennis ball;yoga mat;dumbbell;skipping rope;resistance band;gym gloves;shaker;swimming goggles;cycling;table tennis;
t shirt;socks;innerwear;bra;panty;boxer;vest;shorts;track pants;kurta;saree;leggings;thermal;jacket;sweater;cap;belt;wallet;handbag;backpack;sunglasses;watch;slippers;shoes;shoe polish;handkerchief;scarf;baby clothes;
earrings;necklace;bangles;ring;bracelet;hair clip;hair band;comb;mehendi;bindi;
diaper;baby wipes;baby bottle;baby food;baby lotion;baby soap;feeding bottle;teether;stroller;
dog food;cat food;dog treats;cat litter;dog toy;leash;pet shampoo;fish food;bird food;aquarium;
lipstick;kajal;foundation;nail polish;makeup brush;face wash;sunscreen;serum;moisturiser;face mask;perfume;deodorant;body lotion;soap;body wash;shampoo;conditioner;hair oil;hair colour;hair serum;hair spray;shaving cream;razor;beard oil;lip balm;cotton;nail cutter;
toothpaste;toothbrush;mouthwash;sanitary pads;tampons;menstrual cup;condom;lubricant;pregnancy test;
protein powder;whey protein;creatine;vitamin;omega 3;ashwagandha;chyawanprash;ors;pain relief;balm;band aid;thermometer;bp monitor;face mask n95;sanitizer;cough syrup;antacid;massager;heating pad;hot water bag;knee support;glucometer;
detergent;fabric conditioner;dishwash;floor cleaner;toilet cleaner;glass cleaner;insect killer;mosquito repellent;rat trap;tissue;toilet paper;foil;cling wrap;naphthalene balls;air freshener;
atta;rice;dal;sugar;salt;oil;ghee;olive oil;masala;turmeric;dry fruits;almonds;cashew;raisins;dates;seeds mix;makhana;honey;jam;peanut butter;ketchup;mayonnaise;pickle;papad;noodles;pasta;soup;oats;muesli;cornflakes;poha;vermicelli;
milk;curd;paneer;cheese;butter;eggs;bread;cake;cookies;biscuits;rusk;chips;namkeen;popcorn;chocolate;candy;chewing gum;ice cream;frozen snacks;frozen peas;sausages;chicken;fish;prawns;mutton;tofu;
tea;green tea;coffee;juice;soft drink;energy drink;soda;coconut water;water;health drink;protein bar;sugar free;vegan;gluten free;organic;korean;sweets;gulab jamun;mango;apple;banana;onion;tomato;potato;mushroom;avocado;flowers;coriander""".replace("\n", "").split(";")
W = [w.strip() for w in W if w.strip()]
found, first, lock, qstat = {}, {}, threading.Lock(), {}
def prods(d): return [p for p in ((d.get("searchResponse") or {}).get("products") or []) if p.get("asin")]
def search(w):
    if time.time() - T0 > LIMIT: return
    got, off, tot = set(), 0, 0
    while off is not None and off < 40 and time.time() - T0 < LIMIT:
        d = s.get_json("/tez/browse/searchByKeyword", {"keyword": w, "brandId": s.brand_id, "offset": off})
        m = (d.get("searchResponse") or {}).get("metadata") or {}
        ps = prods(d); tot = m.get("totalResultsFound") or tot
        fresh = 0
        with lock:
            for p in ps:
                fresh += p["asin"] not in got; got.add(p["asin"])
                if p["asin"] not in found: found[p["asin"]] = p; first[p["asin"]] = (w, off)
        if not m.get("hasMoreResults") or not ps: off = None; break
        # stop deep paging where everything is already known, after 4 pages
        if off >= 3 and all(p["asin"] in known for p in ps) and not any(a not in known for a in got): break
        off = m.get("nextOffset") if (m.get("nextOffset") or 0) > off else off + 1
    qstat[w] = (len(got), sum(a not in known for a in got), tot, off is None)
# 1. do lists really end where the scanner stops?
def beyond(n):
    items, _, _ = s.read_category(n); a0 = {p["asin"] for p in items}; pages = 0; extra = set()
    for off in range(max(1, len(a0)//10), max(1, len(a0)//10) + 1): pass
    k = 0
    while True:
        d = s.get_json("/tez/browse/category", {"nodeId": n, "brandId": s.brand_id, "offset": k})
        if not amazon._products(d) or k > 30: break
        k += 1
    for off in (k + 1, k + 2, k + 4):
        extra |= {p["asin"] for p in amazon._products(s.get_json("/tez/browse/category", {"nodeId": n, "brandId": s.brand_id, "offset": off}))} - a0
    return n, len(a0), k, len(extra)
random.seed(1)
big = sorted(nodes, key=nodes.get, reverse=True)[:6]; samp = big + random.sample([n for n in nodes if n not in big and nodes[n]], 8)
with ThreadPoolExecutor(4) as ex:
    for r in ex.map(beyond, samp): print("LISTEND", r)
    # 2. lists the app links to that the scanner didn't read
    links = s.home_nodes | s.storefront_nodes()
    for path in ("/tez/browse/merch", "/tez/browse/merch/g", "/tez/browse/deals"):
        d = s.get_json(path, {"brandId": s.brand_id, "offset": 0}); links |= set(amazon.NODE_RE.findall(json.dumps(d)))
        print("PAGE", path, "widgets", len(d.get("widgets") or []), [str(w.get("title"))[:30] for w in (d.get("widgets") or [])][:8])
    print("LINKED", len(links), "not read by scanner", [n for n in links if n not in nodes][:20])
    try: list(ex.map(search, W))
    except amazon.Blocked as e: print("BLOCKED", e)
print("SWEEP words", len(qstat), "of", len(W), "requests", s.requests, "throttled", s.throttled, "secs", round(time.time() - T0))
buy = {a: p for a, p in found.items() if amazon.in_stock(p) and amazon.parse_product(p)}
miss = {a: p for a, p in buy.items() if a not in known}
stale = [a for a in buy if a in known and known[a] < last - 1200]
print("FOUND", len(found), "buyable", len(buy), "never seen", len(miss), "known but not in latest scan", len(stale))
types = collections.Counter(str((p.get("availability") or {}).get("type")) for p in found.values()); print("STATUS", dict(types))
allv = set()
def asins(o):
    if isinstance(o, dict):
        if isinstance(o.get("asin"), str): allv.add(o["asin"])
        for v in o.values(): asins(v)
    elif isinstance(o, list):
        for v in o: asins(v) if not isinstance(v, str) else None
for p in found.values(): asins(p.get("variations"))
print("VARIANTS", len(allv), "not known and not found by search", len([a for a in allv if a not in known and a not in found]))
print("QUERY", json.dumps({w: q for w, q in qstat.items() if q[1]}))
for a, p in miss.items():
    it = amazon.parse_product(p)
    print("MISS", json.dumps([a, it["name"][:90], it["price"], it["mrp"], it["discount"], p.get("productCategory"), p.get("productType"), first[a][0], first[a][1]]))
for a in stale[:40]: print("STALE", a, round((last - known[a]) / 3600, 1), found[a]["title"][:60])
s.close()
