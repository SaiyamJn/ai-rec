"""Countries and trading cities by the names people use, for reading requests in plain words."""

# ISO code: what people call the country or things from it
_COUNTRIES = {
    "AE": "united arab emirates, uae, emirates", "AU": "australia, australian", "BD": "bangladesh, bangladeshi",
    "BE": "belgium, belgian", "BR": "brazil, brazilian, brasil", "CA": "canada, canadian", "CH": "switzerland, swiss",
    "CN": "china, chinese", "DE": "germany, german, deutschland", "ES": "spain, spanish", "FR": "france, french",
    "GB": "united kingdom, uk, great britain, britain, british, england, english", "HK": "hong kong",
    "ID": "indonesia, indonesian", "IN": "india, indian, bharat", "IT": "italy, italian", "JP": "japan, japanese",
    "KR": "south korea, korea, korean", "LK": "sri lanka", "MX": "mexico, mexican", "MY": "malaysia, malaysian",
    "NL": "netherlands, the netherlands, holland, dutch", "NP": "nepal", "PL": "poland, polish", "SA": "saudi arabia, saudi",
    "SE": "sweden, swedish", "SG": "singapore, singaporean", "TH": "thailand, thai", "TR": "turkey, turkish, turkiye",
    "US": "united states, united states of america, usa, america, american", "VN": "vietnam, vietnamese",
    "ZA": "south africa, south african",
}
_CITIES = {
    "AE": "Dubai, Abu Dhabi", "AU": "Sydney, Melbourne", "BD": "Dhaka, Chittagong", "BE": "Antwerp, Brussels",
    "BR": "Sao Paulo, Rio de Janeiro, Brasilia, Santos, Manaus", "CA": "Toronto, Vancouver, Montreal", "CH": "Zurich, Geneva",
    "CN": "Shanghai, Shenzhen, Beijing, Chengdu, Wuhan, Guangzhou, Ningbo, Qingdao, Tianjin",
    "DE": "Frankfurt, Hamburg, Berlin, Munich, Cologne, Stuttgart, Leipzig, Bremen", "ES": "Madrid, Barcelona, Valencia",
    "FR": "Paris, Lyon, Marseille, Le Havre", "GB": "London, Manchester, Birmingham, Liverpool, Felixstowe",
    "ID": "Jakarta, Surabaya",
    "IN": "Delhi, Mumbai, Bangalore, Chennai, Hyderabad, Pune, Kolkata, Ahmedabad, Jaipur, Kochi, Surat, Lucknow, Nagpur, "
          "Indore, Bhopal, Chandigarh, Coimbatore, Visakhapatnam, Gurgaon, Noida, Goa, Guwahati, Patna, Vadodara",
    "IT": "Milan, Rome, Genoa, Turin", "JP": "Tokyo, Osaka, Yokohama, Nagoya", "KR": "Seoul, Busan, Incheon", "LK": "Colombo",
    "MX": "Mexico City, Monterrey, Guadalajara, Tijuana", "MY": "Kuala Lumpur, Port Klang, Penang", "NL": "Rotterdam, Amsterdam",
    "NP": "Kathmandu", "PL": "Warsaw, Gdansk", "SA": "Riyadh, Jeddah, Dammam", "SE": "Stockholm, Gothenburg", "SG": "Singapore",
    "TH": "Bangkok", "TR": "Istanbul, Izmir",
    "US": "New York, Los Angeles, Chicago, Dallas, Atlanta, Seattle, Houston, Miami, San Francisco, Boston, Austin, Phoenix, "
          "Denver, Detroit, Philadelphia, Newark, Savannah, Long Beach",
    "VN": "Hanoi, Ho Chi Minh City, Haiphong", "ZA": "Johannesburg, Durban, Cape Town",
}
OTHER_NAMES = {
    "bengaluru": "Bangalore", "bangaluru": "Bangalore", "blr": "Bangalore", "new delhi": "Delhi", "delhi ncr": "Delhi", "ncr": "Delhi",
    "bombay": "Mumbai", "madras": "Chennai", "calcutta": "Kolkata", "poona": "Pune", "cochin": "Kochi", "vizag": "Visakhapatnam",
    "gurugram": "Gurgaon", "baroda": "Vadodara", "nyc": "New York", "new york city": "New York", "muenchen": "Munich",
    "koeln": "Cologne", "peking": "Beijing", "canton": "Guangzhou", "saigon": "Ho Chi Minh City", "rio": "Rio de Janeiro",
}

AREAS = {
    "europe": "DE GB NL FR BE ES IT PL SE CH".split(), "european": "DE GB NL FR BE ES IT PL SE CH".split(),
    "asia": "IN CN SG JP KR HK TH VN MY ID BD LK NP".split(), "asian": "IN CN SG JP KR HK TH VN MY ID BD LK NP".split(),
    "north america": "US CA MX".split(), "south america": ["BR"], "latin america": "BR MX".split(),
    "middle east": "AE SA TR".split(), "africa": ["ZA"],
}

COUNTRY_NAMES = {code: names.split(", ") for code, names in _COUNTRIES.items()}
CITY_COUNTRY = {city: code for code, cities in _CITIES.items() for city in cities.split(", ")}
