"""
The words people use in requests, for understanding.py. A text such as "air, by plane" lists phrases.

None of it is tied to one kind of data: a word only counts when the table at hand has a value or a column for it.
"""

# --- The prebuilt domains ------------------------------------------------------------------

DOMAIN_WORDS = {
    "logistics_carriers": "carrier, carriers, transporter, transporters, courier, couriers, airline, airlines, trucker, truckers, "
                          "forwarder, forwarders, haulier, hauliers, 3pl, 3pls, trucking company, trucking companies, freight company, "
                          "freight companies, logistics company, logistics companies, shipping company, shipping companies, "
                          "shipping line, shipping lines, transport company, transport companies, logistics partner, logistics provider",
    "logistics_lanes": "lane, lanes, route, routes, trade lane, corridor, corridors",
    "logistics_warehouses": "warehouse, warehouses, warehousing, distribution center, distribution centre, distribution centers, "
                            "fulfillment center, fulfilment centre, fulfillment centers, storage, storage facility, storage space, "
                            "depot, depots, godown, godowns",
    "supply_chain_suppliers": "supplier, suppliers, vendor, vendors, manufacturer, manufacturers",
    "supply_chain_materials": "material, materials, raw material, raw materials",
    "supply_chain_skus": "sku, skus, product, products, item, items",
}
# These also name what is being shipped, bought or stored: "a warehouse for my products".
OBJECT_WORDS = {"product", "products", "item", "items", "material", "materials", "raw"}

# --- Values --------------------------------------------------------------------------------

# Values that tables often have, and what else people say for them.
SAME_VALUE = [
    ("air", "plane, planes, flight, flights, fly, flying, airfreight, aircraft, aeroplane, airplane, airline, airlines"),
    ("sea, ocean", "sea, ocean, by ship, vessel, vessels, boat, maritime, sea freight, ocean freight"),
    ("road", "truck, trucks, trucking, trucker, truckers, lorry, lorries, by van, highway"),
    ("rail", "train, trains, railway, railways"),
    ("multimodal", "intermodal, combined transport"),
    ("chilled", "cold, cool, cooled, refrigerated, fridge, cold storage, cold chain, perishable, perishables"),
    ("frozen", "cold, freezer, deep freeze, cold storage, cold chain"),
    ("full-auto", "automated, automation, automatic, fully automated, robotic"),
    ("metals", "metal, steel, aluminium, aluminum"),
    ("aluminum", "aluminium"),
    ("premium", "top grade, highest grade"),
    ("comedy", "funny, hilarious, humorous, humour, humor, comic, comical, lighthearted, laugh, laughs, laughing"),
    ("horror", "scary, spooky, creepy, terrifying, frightening, scare, scared"),
    ("drama", "dramatic, emotional, tearjerker, cry"),
    ("action", "action packed, fights, fighting, explosions"),
    ("adventure", "adventurous, adventures"),
    ("mystery", "mysterious, mysteries, detective, whodunit"),
    ("romance, romantic", "romantic, romance, love story, love stories"),
    ("science fiction, sci-fi", "science fiction, sci-fi, sf"),
    ("thriller", "suspense, suspenseful, thrilling"),
    ("animation, animated", "animated, animation, cartoon, cartoons"),
    ("family, children, kids", "kids, kid, children, child, childrens, family, kid friendly, family friendly, child friendly"),
    ("documentary", "documentaries, docu"),
    ("biography, biographical", "biographical, biography, biopic, biopics"),
    ("history, historical", "historical, history"),
    ("music, musical", "music, musical"),
    ("fantasy", "magical"),
    ("petrol, gasoline, gas", "petrol, gasoline, gas"),
    ("electric, ev", "electric, ev, evs, electrical"),
    ("automatic, auto", "automatic, auto, automated"),
    ("manual", "stick shift, stick"),
    ("suv", "sport utility, sports utility"),
    ("sedan, saloon", "sedan, saloon"),
    ("grey, gray", "grey, gray"),
    ("macos, mac", "mac, macos, macbook, os x"),
    ("women, female, womens", "women, woman, womens, female, ladies, lady"),
    ("men, male, mens", "men, man, mens, male, gents"),
    ("vegetarian, veg", "vegetarian, veg, meatless"),
    ("beginner, easy", "beginner, beginners, easy, novice, starter"),
    ("advanced, hard, difficult", "advanced, expert, experts, hard, difficult"),
    ("free", "gratis, no cost, free of charge"),
    ("new", "brand new, unused"),
    ("used", "second hand, secondhand, pre owned"),
]
# The codes of languages, for columns that hold them.
LANGUAGES = {
    "ar": "arabic", "bn": "bengali, bangla", "cn": "cantonese, chinese", "cs": "czech", "da": "danish", "de": "german", "el": "greek",
    "en": "english", "es": "spanish", "et": "estonian", "fa": "persian, farsi", "fi": "finnish", "fr": "french", "gu": "gujarati",
    "he": "hebrew", "hi": "hindi", "hu": "hungarian", "id": "indonesian", "is": "icelandic", "it": "italian", "ja": "japanese",
    "kn": "kannada", "ko": "korean", "ml": "malayalam", "mr": "marathi", "ms": "malay", "nb": "norwegian", "nl": "dutch",
    "no": "norwegian", "pa": "punjabi", "pl": "polish", "pt": "portuguese", "ro": "romanian", "ru": "russian", "sr": "serbian",
    "sv": "swedish", "ta": "tamil", "te": "telugu", "th": "thai", "tl": "tagalog, filipino", "tr": "turkish", "uk": "ukrainian",
    "ur": "urdu", "vi": "vietnamese", "zh": "chinese, mandarin",
}
SAME_FLAG = [  # word in the name of a yes/no column, what people say
    ("hazardous, hazmat", "hazardous, hazmat, dangerous goods, flammable"),
    ("temperature", "temperature controlled, refrigerated, reefer, cold, chilled, frozen, cold chain, perishable, perishables"),
    ("tracking", "tracking, tracked, trackable, track, gps"),
]
WEAK_VALUES = {"low", "medium", "high", "y", "n", "yes", "no", "true", "false", "other"}  # only next to a word from the column's name
# What people say next to a value to tell which column they mean, by a word in that column's name.
SAID_FOR = {
    "director": "directed directs", "cast": "starring stars star actor actors actress acted acting featuring", "actor": "starring acted",
    "actors": "starring acted", "stars": "starring acted", "author": "written wrote", "writer": "written wrote", "artist": "sung singer",
    "singer": "sung", "publisher": "published", "studio": "produced", "language": "speaking spoken",
}
PERSON_WORDS = {"user", "person", "customer", "member", "client", "viewer", "reader", "listener", "shopper", "buyer", "subscriber", "id"}

# --- Columns -------------------------------------------------------------------------------

# What a number can measure, besides the concepts in columns.py: a pattern for the column name in snake_case.
MEASURES = {
    "popularity": r"popular|(^|_)votes?(_|$)|downloads|installs|(^|_)sales(_|$)|(^|_)sold(_|$)|(^|_)views(_|$)|followers|subscribers|"
                  r"(ratings?|reviews?)_count|(num|no|number|count|total)_(of_)?(ratings|reviews)",
    "duration": r"runtime|duration|(^|_)length|(^|_)pages|playtime|(cook|cooking|prep|total)_time",
    "power": r"power|(^|_)b?hp(_|$)|torque|top_speed|engine|(^|_)cc(_|$)|displacement",
    "weight": r"weight",
    "size": r"(^|_)size|screen|display|(^|_)area(_|$)|sqft|boot_|(^|_)rooms(_|$)",
    "safety": r"safety|airbag|ncap",
    "wear": r"driven|odometer|mileage_km$|^kms?$",
    "lasting": r"longevity|durab|lifespan|battery",
    "pay": r"salary|wage|(^|_)pay(_|$)|compensation|stipend|(^|_)(ctc|lpa)(_|$)",
}
PREFERENCES = [  # what a column measures, which end is asked for, how people say it. The first one the table has a column for counts.
    ("cost", "low", "cheap, cheapest, cheaper, affordable, economical, inexpensive, low cost, lowest cost, low price, lowest price, "
                    "low priced, least expensive, less expensive, budget, cost effective, save money, best value, good value, value for money"),
    ("cost", "high", "expensive, most expensive, highest cost, highest price, luxury, luxurious, high end"),
    ("speed", "low", "fast, fastest, faster, quick, quickest, quicker, quickly, urgent, urgently, asap, rapid, soonest, speedy, "
                     "shortest transit, shortest time, shortest lead time, short lead time, least time, in a hurry"),
    ("speed", "high", "slow, slowest"),
    ("reliability", "high", "reliable, reliability, dependable, trusted, trustworthy, on time, punctual, consistent, "
                            "no delay, no delays, not delay, without delay, without delays, not late, never late"),
    ("popularity", "low", "hidden gem, hidden gems, lesser known, less known, underrated, obscure, less popular, least popular"),
    ("popularity", "high", "popular, most popular, more popular, trending, famous, well known, blockbuster, blockbusters, bestselling, "
                           "best selling, bestseller, bestsellers"),
    ("rating", "high", "best rated, highest rated, top rated, well rated, high rated, highly rated, better rated, popular, most popular, "
                       "more popular, best reviewed, good reviews, great reviews, good ratings, high ratings, acclaimed"),
    ("rating", "low", "worst rated, lowest rated"),
    ("quality", "high", "high quality, best quality, highest quality, top quality, good quality"),
    ("capacity", "high", "big, bigger, biggest, large, larger, largest, spacious, huge, high capacity, highest capacity, most space"),
    ("capacity", "low", "small, smaller, smallest, tiny"),
    ("distance", "low", "nearest, closest, shortest, shorter"),
    ("risk", "low", "safe, safest, safer, low risk, lowest risk"),
    ("safety", "high", "safe, safest, safer"),
    ("shelf life", "high", "long lasting, longest lasting, long shelf life, longest shelf life"),
    ("order size", "low", "small orders, small order, low moq, lowest moq, small quantities"),
    ("wear", "low", "low mileage, least driven, less driven, barely used, hardly used"),
    ("efficiency", "high", "fuel efficient, most fuel efficient, efficient, good mileage, best mileage, better mileage, great mileage, "
                           "high mileage, highest mileage, more mileage, fuel economy, economical"),
    ("duration", "low", "short, shorter, shortest, quick, brief"),
    ("duration", "high", "long, longer, longest, lengthy"),
    ("lasting", "high", "long lasting, longest lasting, lasts long, durable, most durable"),
    ("pay", "high", "high paying, highest paying, best paying, well paying, well paid, highest paid, best paid, high salary, highest salary, "
                    "good salary, best salary, good pay"),
    ("weight", "low", "light, lighter, lightest, lightweight, light weight, portable"),
    ("weight", "high", "heavy, heavier, heaviest"),
    ("power", "high", "powerful, most powerful, more powerful, strong, stronger, strongest, fast, fastest, faster, quick, quickest, sporty"),
    ("size", "high", "big, bigger, biggest, large, larger, largest, spacious, huge"),
    ("size", "low", "small, smaller, smallest, compact, tiny"),
    ("year", "high", "new, newer, newest, brand new, latest, recent, recently, more recent, most recent, modern, contemporary, just released"),
    ("year", "low", "old, older, oldest, classic, classics, vintage, retro, old school"),
]
# Before the name of any number: "highest torque", "more ram", "better camera".
MORE_OF = set("highest most greatest longest maximum biggest largest high higher more big bigger large larger long longer huge".split())
LESS_OF = set("lowest least fewest minimum smallest shortest low lower less fewer small smaller short shorter little".split())
BETTER = {"good", "best", "better", "great", "by"}  # the better end, where a column has one
ORDERS = {  # after the name of a number, the end that comes first: "price low to high"
    "low": "low to high, lowest to highest, ascending order, ascending, lowest first, smallest first, shortest first, least first",
    "high": "high to low, highest to lowest, descending order, descending, highest first, largest first, biggest first, longest first, most first",
}
CONCEPT_WORDS = {
    "cost": "cost costs price prices priced rate rates charge charges fee spend budget usd dollar dollars eur euro euros gbp inr rupees rupee "
            "rs $ € £ ₹",
    "speed": "transit time delivery lead turnaround",
    "reliability": "reliability reliable on punctuality",
    "rating": "rating ratings rated stars star",
    "quality": "quality score",
    "capacity": "capacity space size",
    "distance": "distance length",
    "coverage": "radius reach coverage",
    "shelf life": "shelf life",
    "order size": "order moq minimum",
    "efficiency": "mileage efficiency economy",
    "popularity": "popularity votes",
    "duration": "runtime duration length long",
    "power": "power horsepower",
    "wear": "driven mileage",
    "pay": "salary pay paying paid wage wages",
    "year": "year released made built manufactured",
}
CURRENCY = {"$", "€", "£", "₹", "rs", "inr", "usd", "eur", "gbp", "dollars", "dollar", "rupees", "rupee", "euros", "euro", "bucks"}

# --- Numbers -------------------------------------------------------------------------------

_UNITS = {  # what column names call a unit: what people write
    "days": "day days",
    "hours hour hrs hr": "hour hours hr hrs",
    "minutes minute mins min": "minute minutes min mins",
    "seconds secs sec": "second seconds sec secs",
    "ms milliseconds": "ms milliseconds millisecond",
    "weeks": "week weeks",
    "months month": "month months",
    "years yrs": "year years yr yrs",
    "km kms": "km kms kilometers kilometres kilometer kilometre",
    "miles": "mile miles",
    "kg kgs": "kg kgs kilos kilo kilogram kilograms",
    "grams g gm": "gram grams g gm gms",
    "lbs lb pounds": "lb lbs pound pounds",
    "pallets": "pallet pallets",
    "sqft": "sqft sq feet",
    "cbm": "cbm cubic",
    "teu": "teu teus containers",
    "tons": "ton tons tonnes",
    "pct percent percentage": "% percent pct",
    "qty quantity": "units pieces pcs",
    "cc": "cc",
    "bhp hp horsepower": "bhp hp horsepower ps",
    "kw": "kw kilowatt kilowatts",
    "kwh": "kwh",
    "mah": "mah",
    "tb": "tb terabyte terabytes",
    "gb": "gb gig gigs gigabyte gigabytes",
    "mb": "mb megabyte megabytes",
    "mp megapixel megapixels": "mp megapixel megapixels",
    "hz": "hz hertz",
    "ghz": "ghz",
    "inches inch in": "inch inches",
    "cm": "cm centimeters centimetres",
    "mm": "mm millimeters millimetres",
    "litres liters l": "litre litres liter liters l",
    "ml": "ml",
    "watts watt w": "watt watts w",
    "kmpl": "kmpl",
    "mpg": "mpg",
    "kmph": "kmph kph",
    "mph": "mph",
    "seats seat seating seater passengers": "seat seats seater seaters passenger passengers",
    "doors door": "door doors",
    "bedrooms bedroom beds bhk": "bedroom bedrooms bed beds bhk",
    "bathrooms bathroom baths": "bathroom bathrooms bath baths",
    "pages page": "page pages",
    "persons people guests serves servings players capacity": "people persons person guests guest players servings",
    "calories kcal cal": "calorie calories kcal cal",
}
UNITS = {said: held.split()[0] for held, words in _UNITS.items() for said in words.split()}  # "hrs" -> "hours"
UNIT_NAMES = {held.split()[0]: set(held.split()) for held in _UNITS}  # "hours" -> the words for it in column names
CONVERSIONS = {  # what people write, what the column holds: how many times as much
    ("hours", "minutes"): 60, ("minutes", "hours"): 1 / 60, ("minutes", "seconds"): 60, ("seconds", "minutes"): 1 / 60,
    ("hours", "seconds"): 3600, ("minutes", "ms"): 60_000, ("seconds", "ms"): 1000, ("hours", "ms"): 3_600_000,
    ("hours", "days"): 1 / 24, ("weeks", "days"): 7, ("months", "days"): 30,
    ("years", "months"): 12, ("months", "years"): 1 / 12, ("tb", "gb"): 1024, ("gb", "tb"): 1 / 1024, ("gb", "mb"): 1024,
    ("mb", "gb"): 1 / 1024, ("kg", "grams"): 1000, ("grams", "kg"): 0.001, ("lbs", "kg"): 0.4536, ("kg", "lbs"): 2.2046,
    ("miles", "km"): 1.609, ("km", "miles"): 0.6214, ("cm", "mm"): 10, ("inches", "cm"): 2.54, ("cm", "inches"): 0.3937,
}
DECADES = {"fifties": "50s", "sixties": "60s", "seventies": "70s", "eighties": "80s", "nineties": "90s"}
TIME_UNITS = {"hours", "minutes", "seconds"}
TIMES = {  # numbers people shorten
    "k": 1e3, "thousand": 1e3, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "million": 1e6, "millions": 1e6, "mn": 1e6,
    "crore": 1e7, "crores": 1e7, "cr": 1e7, "billion": 1e9, "bn": 1e9,
}
NUMBER_WORDS = {w: i for i, w in enumerate("one two three four five six seven eight nine ten".split(), 1)}
AT_MOST = "under, below, within, less than, fewer than, at most, up to, upto, max, maximum, no more than, not more than, cheaper than, " \
          "lower than, shorter than, faster than, smaller than, not exceeding, not over, not above, till, until, <, <="
STRICTLY = {"under", "below", "than", "over", "above", "<", ">"}  # limits with one of these leave out the number itself
AT_LEAST = "over, above, more than, at least, atleast, min, minimum, greater than, higher than, larger than, bigger than, longer than, " \
           "no less than, not less than, not under, not below, better than, since, starting from, starting at, >, >="
BEFORE = "before, older than, earlier than, prior to"  # for years: not the year itself
AFTER = "after, newer than, later than"
ABOUT = "around, about, approximately, approx, roughly, close to, near"
OR_LESS = "or less, or fewer, or under, or below, or lower, or older, or earlier, max, maximum, at most"
OR_MORE = "or more, or above, or over, or higher, or newer, or later, and above, and up, onwards, onward, plus, min, minimum, at least"

# --- The rest ------------------------------------------------------------------------------

LIKE = "like, similar to, similar, alternative to, alternatives to, alternative for, alternatives for, instead of, replacement for, " \
       "replace, comparable to, same as"
LIKED = "loved, liked, enjoyed, love, enjoy, fan of, fans of"  # what follows is an item only when the table has one by that name
NEGATIONS = {"no", "not", "without", "non", "except", "excluding", "avoid", "avoiding", "hate", "hated", "dislike", "disliked", "never", "outside"}
AFTER_A_NO = {"show", "give", "want", "need", "see", "watch"}  # "no show me ..." is an answer, and refuses nothing
EXCEPT = r"\b(anything|anywhere|everything|everywhere|all) (but|except|other than|apart from)\b|\b(other than|apart from|aside from)\b"
# Before the name of an item: somebody who has it does not need it recommended.
HAD = "seen, watched, played, visited, finished, tried, have read, already read, already have, already own, already know, already bought, " \
      "have bought, been to, skip, remove, drop, ignore, forget"
UNDO = {"any", "forget", "ignore", "remove", "drop", "clear"}  # before a column or a value that no longer matters
ADDS = "also, too, as well, add, plus, in addition"  # next to what was asked for before, not instead of it
# What can stand between a negation and what it is about: "I do not want any horror".
PASSED_OVER = set("a an any anything the want like about for by in from with of be is are too very much really show me see have having include "
                  "including contain containing need watch only fan through via near at around".split())
REFERS_BACK = "there, same, also, too, instead, those, these, that route, this route, what about, how about, for it, and a, and the, now"
# For conversations about one table. A message with one of these changes the request before it ...
CHANGES = "same, also, too, instead, those, these, them, ones, only, now, rather, what about, how about, add, plus, as well, this time, " \
          "forget, ignore, remove, drop, clear"
COMPARED = "cheaper, pricier, faster, quicker, slower, bigger, larger, smaller, shorter, longer, newer, older, safer, stronger, lighter, " \
           "heavier, better, fewer, more, less"  # ... and so do these, unless it says with what: "like Heat, but newer"
POINTS_BACK = "it, that, one"  # ... these do so unless it also says what kind of thing is wanted
OPENERS = "i want, i need, i am looking for, looking for, show, find, recommend, suggest, give, get me, search, list, what are, which, " \
          "is there, are there, do you have, help me, i like"
RESETS = "start over, start again, reset, new search, forget it, forget everything, forget all, clear all, clear everything, restart, " \
         "remove all filters, clear filters, no filters"
EXAMPLE_TOPICS = "love war family school music travel crime murder history ocean dog christmas space magic robot health photo video garden " \
                 "summer money business food friendship science sports design".split()  # for an example such as "Movies about love"
MORE = {"more", "next", "else", "other", "others", "another", "different", "additional", "surprise"}
SHOWS = {"show", "see", "list", "them", "those", "these", "they", "which", "ones", "best", "top", "recommend", "suggest", "yes", "again"}
ASKS_VALUES = {"what", "which", "list", "all", "available", "every"}  # "which brands are there"
REGION_WORDS = {"northern": "north", "southern": "south", "eastern": "east", "western": "west"}
# What the rows of a table can be. They say what someone wants from it, not what it should be like.
THINGS = set(
    "movie movies film films show shows series title titles picture pictures car cars vehicle vehicles automobile automobiles auto autos ride "
    "bike bikes motorcycle motorcycles motorbike motorbikes scooter scooters cycle cycles book books novel novels read reads story stories "
    "software softwares app apps application applications program programs tool tools platform platforms game games videogame videogames "
    "song songs track tracks hit hits album albums music artist artists phone phones mobile mobiles smartphone smartphones handset handsets laptop "
    "laptops computer computers device devices gadget gadgets product products item items model models brand brands thing things hotel hotels "
    "restaurant restaurants place places cafe cafes recipe recipes dish dishes meal meals food foods course courses class classes job jobs "
    "role roles position positions house houses home homes flat flats apartment apartments property properties shoe shoes clothes dress "
    "dresses outfit outfits stock stocks company companies university universities college colleges school schools option options choice "
    "choices result results entry entries row rows record records pick picks idea ideas suggestion suggestions recommendation "
    "recommendations".split()
)
# Different words for the same rows.
SAME_THING = [set(words.split()) for words in (
    "movie movies film films picture pictures",
    "car cars vehicle vehicles automobile automobiles auto autos",
    "bike bikes motorcycle motorcycles motorbike motorbikes",
    "book books novel novels",
    "app apps application applications software softwares program programs tool tools platform platforms",
    "game games videogame videogames",
    "song songs track tracks",
    "phone phones mobile mobiles smartphone smartphones handset handsets",
    "laptop laptops computer computers",
    "recipe recipes dish dishes meal meals",
    "course courses class classes",
    "job jobs role roles position positions",
    "home homes property properties",
)]
# Filler, but not in "a love story" or "family movies".
SAYS_MORE_BEFORE_A_THING = {"love", "family", "friend", "friends", "wife", "husband", "parents", "team", "night", "morning", "weekend"}
# Talk about shipping: filler for the prebuilt domains, but in other data "space" or "business" can be what something is about.
SHIPPING_TALK = set(
    "send sending ship shipping move moving transport transporting goods cargo freight supply chain logistics delivery deliver delivering "
    "company companies service services shipment shipments store storing storage business industry market total order orders grade class "
    "pallets pallet units pieces capacity reliable express standard safely city country region".split()
)
FILLER = SHIPPING_TALK | set(
    "a an the of for to from in on at by via with and or i we me my our us you it is are be do can could would should will want wants "
    "need needs needed find show give get getting go going "
    "please some any best better good great top worst recommend recommended recommendation suggest list which what who where how when "
    "that this there these those than then per between into out within under over above below about around near more most less least "
    "option options way ways using through "
    "have has only also just like looking help choose pick ideal suitable right new old place places "
    "time times days small large price prices cost costs quality rating rated "
    "hey hi hello thanks thank pls plz kindly sir madam ok okay sure actually really very much many lot lots bit maybe perhaps am was were been "
    "did does ca wo may might must if because since while as tell give provide know see check detail details info information something "
    "ask asking asked question questions surprise all every each anything someone thing things client clients customer customers team boss "
    "today tomorrow soon later currently nearby value change changes "
    "likes print refer scope stats produces thats whats its lets average avg mean number take takes taking took "
    "but so not no without except yet still even else ones one them they their he she his her him your yours mine cool nice amazing awesome "
    "perfect interesting decent proper kind kinds type types sort sorts genre genres category categories feel feels feeling watch watching "
    "watched seen view viewing play playing played listen listening buy buying bought purchase purchasing rent renting drive driving ride "
    "riding use used install installing eat eating cook cooking stay staying visit visiting read reading try trying enjoy enjoyed love loved "
    "liked favourite favorite tonight weekend night evening morning day week family friend friends girlfriend boyfriend wife husband mom dad "
    "parents people person guys everyone anyone user users myself make makes made making set based being got had let say said search searching "
    "available availability fine exist exists same such other others another few several enough both either every each whole full lets start back "
    "again already hated disliked never plot named called name names title come comes coming work works working worth keep keeps look looks "
    "put run wise range popular outside anywhere everywhere "
    "directed directs starring stars star actor actors actress acted acting featuring written wrote sung singer produced published speaking "
    "spoken released built manufactured onwards onward plus prefer preferably preferred ideally basically mostly mainly especially "
    "sorted sorting ordered rank ranked ranking arrange arranged".split()
)

