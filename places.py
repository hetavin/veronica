"""The time in a place, without internet: the time zones of Windows, the list of countries and cities of the package tzdata, and some more names.
    look("London") -> ("London", "Europe/London")     Unknown: this place is not known.   Several: a country with several times"""
import re, sys, unicodedata
from datetime import datetime
from functools import lru_cache
from importlib import resources
from zoneinfo import ZoneInfo
from common import near
if sys.platform == "darwin":
    import mac as win
else:
    import win

E, C, M, P = "America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles"
CITIES = {E: "new york city,nyc,ny,washington,washington dc,boston,miami,atlanta,philadelphia,orlando,tampa,cleveland,akron,pittsburgh,charlotte,baltimore,jacksonville,columbus,cincinnati,buffalo,raleigh", C: "dallas,houston,austin,san antonio,milwaukee,minneapolis,des moines,st louis,new orleans,kansas city,nashville,memphis,oklahoma city,omaha",
          M: "salt lake city,albuquerque,el paso", P: "la,san francisco,san diego,seattle,las vegas,portland,sacramento,san jose,oakland,silicon valley,california", "America/Phoenix": "phoenix", "America/Toronto": "ottawa,montreal,quebec", "America/Edmonton": "calgary", "Asia/Kolkata": "ahmedabad,surat,pune,hyderabad,bangalore,bengaluru,jaipur,bombay,madras,calcutta,goa,gujarat,delhi,rajkot,vadodara,lucknow",
          "Asia/Dubai": "abu dhabi,uae,emirates", "Asia/Shanghai": "china,shenzhen,guangzhou,peking", "Europe/Madrid": "spain,barcelona,valencia,seville", "Europe/Lisbon": "portugal,porto", "Europe/Berlin": "munich,hamburg,frankfurt,cologne,stuttgart,dusseldorf,leipzig", "Europe/Paris": "marseille,lyon,nice,toulouse", "Europe/Rome": "milan,naples,venice,florence,turin",
          "Europe/London": "uk,england,britain,great britain,united kingdom,scotland,wales,manchester,birmingham,liverpool,glasgow,leeds,oxford,cambridge", "Europe/Zurich": "geneva,basel,bern", "Europe/Amsterdam": "holland,rotterdam,the hague", "Europe/Istanbul": "ankara,turkiye", "Asia/Seoul": "south korea,korea,busan", "Asia/Tokyo": "kyoto,yokohama", "Asia/Ho_Chi_Minh": "vietnam,hanoi,saigon",
          "Pacific/Auckland": "new zealand,nz,christchurch", "Australia/Sydney": "canberra", "Africa/Johannesburg": "cape town,durban,pretoria", "Africa/Lagos": "abuja", "America/Sao_Paulo": "rio,rio de janeiro,brasilia", "Asia/Riyadh": "jeddah,mecca", "Asia/Jerusalem": "tel aviv", "Africa/Casablanca": "marrakesh,rabat", "Asia/Karachi": "lahore,islamabad", "UTC": "utc,gmt"}
STATES = {E: "new york state,massachusetts,georgia,ohio,pennsylvania,virginia,north carolina,south carolina,new jersey,maryland,connecticut,maine,vermont", C: "texas,illinois,wisconsin,minnesota,iowa,missouri,louisiana,oklahoma,alabama,mississippi,arkansas", M: "colorado,utah,new mexico,wyoming,montana", P: "nevada,washington state,ca", "America/Phoenix": "arizona,az", "Pacific/Honolulu": "hawaii"}
SEVERAL = {"usa": "US", "us": "US", "america": "US", "united states of america": "US", "the us": "US", "the usa": "US"}


class Unknown(LookupError):
    pass


class Several(LookupError):
    pass


def plain(text):
    text = "".join(c for c in unicodedata.normalize("NFKD", text.lower().replace("ß", "ss").replace("ı", "i")) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z]+", " ", text.replace("'", "").replace(".", "")).split())


@lru_cache(1)
def book():
    """({name: zone}, {country name: [zones]}, {zone: country code}, {state: zone})"""
    table = lambda name: [x.split("\t") for x in resources.files("tzdata.zoneinfo").joinpath(name).read_text(encoding="utf-8").splitlines() if x and x[0] != "#"]
    codes, of, zones, cities = dict(table("iso3166.tab")), {}, {}, {}
    for code, _, zone, *_ in table("zone.tab"):
        of[zone] = code
        zones.setdefault(code, []).append(zone)
        cities.setdefault(plain(zone.split("/")[-1].replace("_", " ")), zone)
    for show, zone in win.zones():
        for name in re.sub(r"^\(.*?\)\s*|\(.*?\)", "", show).split(","):
            if plain(name) and "time" not in plain(name) and "utc" not in plain(name):
                cities.setdefault(plain(name), zone)
    more = lambda d: {name: zone for zone, names in d.items() for name in names.split(",")}
    cities.update(more(CITIES))
    lands = {plain(re.sub(r"\(.*?\)", "", name)): zones.get(code, []) for code, name in codes.items()}
    lands.update({k: zones[v] for k, v in SEVERAL.items()})
    return {k: v for k, v in cities.items() if k not in lands or k in more(CITIES)}, lands, of, more(STATES)


def _name(name):
    cities, lands, _, states = book()
    if name == "georgia":                                    # the country or the state of the USA?
        raise Several(name)
    if name in cities:
        return name, cities[name]
    if name in lands and lands[name]:
        now = datetime.now().astimezone()
        if len({now.astimezone(ZoneInfo(z)).utcoffset() for z in lands[name]}) > 1:
            raise Several(name)
        return name, lands[name][0]
    return (name, states[name]) if name in states else None


def same_clock(a, b):
    """The same time in winter and in summer"""
    return all(datetime(2026, m, 1, tzinfo=ZoneInfo(a)).utcoffset() == datetime(2026, m, 1, tzinfo=ZoneInfo(b)).utcoffset() for m in (1, 7))


def look(place):
    cities, lands, of, states = book()
    name = re.sub(r"^(in|the city of) ", "", plain(place))
    if not name:
        raise Unknown(place)
    found = _name(name)
    ws = name.split()
    for i in range(1, len(ws)) if not found else ():         # "sydney australia", "ocho rios jamaica", "paris texas"
        city, land = " ".join(ws[:i]), " ".join(ws[i:])
        if land in states or land in lands or land in cities and land in ("uk", "uae", "nz", "england", "china", "spain", "portugal", "new zealand", "south korea", "vietnam", "scotland"):
            at = cities.get(city)
            mine = {"US"} if land in states else {of.get(z) for z in lands.get(land) or [cities.get(land)]}
            if at and of.get(at) in mine and (land not in states or same_clock(at, states[land]) or (city, land) == ("el paso", "texas")):          # not Portland in Oregon for "portland maine"
                found = city, at
            elif land in states and land not in ("georgia", "texas") or land not in states:
                one = _name(land)                            # raises Several if the country has more than one time
                found = one and (name, one[1])
            else:
                found = name, states[land]
            break
    if not found and len(name) >= 5:                         # one small spelling mistake, if only one place is near
        close = {k for k in {*cities, *lands} if len(k) >= 4 and abs(len(k) - len(name)) < 2 and near(name.replace(" ", ""), k.replace(" ", ""))}
        if len({cities.get(k) or k for k in close}) == 1:
            found = _name(close.pop())
    if not found:
        raise Unknown(place)
    short = {"uk", "uae", "usa", "us", "nyc", "ny", "la", "nz", "utc", "gmt", "az", "ca", "dc"}
    return " ".join(w.upper() if w in short else w if w in ("de", "of", "the") else w.capitalize() for w in found[0].split()), found[1]


def say(now):
    """1:05 pm on Monday, 28 December"""
    return f"{now.hour % 12 or 12}:{now:%M} {'am' if now.hour < 12 else 'pm'} on {now:%A}, {now.day} {now:%B}"
