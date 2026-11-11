# feeds.py — seznam RSS feedů s šablonou
#
# Formát:
#   "název": {
#       "url": "https://...",
#       "type": "news" | "shop" | "blog",
#       "enabled": True/False,
#       "template": "standard" | "szn",
#       "allow": ["domácí", "politika", ...] nebo None,
#   }
#
# Šablony:
#   standard — entry.tags (běžné RSS <category>)
#   szn      — Seznam Zprávy / Novinky: <szn:sections><value>…</value></szn:sections>
#
# allow:
#   - seznam → povolí se JEN tyto kategorie (case-insensitive, tag match)
#   - None   → povolí se vše kromě blacklistu (blocked.py)

RSS_FEEDS = {
    # ═══════════════════════════════════════════════════════
    # ČESKÉ ZPRAVODAJSTVÍ
    # ═══════════════════════════════════════════════════════
    "novinky.cz": {
        "url": "https://www.novinky.cz/rss",
        "type": "news",
        "enabled": True,
        "template": "szn",
        "allow": [
            "domácí", "politika", "ekonomika", "zahraničí",
            "byznys", "finance", "krimi", "svět",
            "válka na ukrajině", "volby", "komunální volby", 
            "volby do senátu", "stalo se", "evropa", "počasí",
        ],
    },
    "seznamzpravy.cz": {
        "url": "https://www.seznamzpravy.cz/rss",
        "type": "news",
        "enabled": True,
        "template": "szn",
        "allow": [
            "domácí", "politika", "ekonomika", "byznys", "svět",
            "firmy", "finance", "kultura", "život v česku",
            "rozhovory", "názory a analýzy", "volby", 
            "komunální volby", "volby do senátu", "právě se děje", "stalo se",
        ],
    },

        # ═══════════════════════════════════════════════════════
    # NĚMECKÉ ZPRAVODAJSTVÍ
    # ═══════════════════════════════════════════════════════
    "bild.de": {
        "url": "https://www.bild.de/feed/politik.xml",
        "type": "news",
        "enabled": True,
        "template": "standard",
        "allow": [
            # ═══ RUBRIKY (top-level sekce BILD) ═══
            # Hlavní rubriky, pod které BILD zařazuje články.
            # Jsou to "koše" — každý článek má aspoň jednu.
            "Inland",                              # Německo (domácí)
            "Ausland und Internationales",         # Zahraničí
            "Politik",                             # Politika obecně
            "Meinung, Kommentare & Kolumnen",      # Názory, komentáře, sloupky
            "Kommentar",                           # Komentář (podrubrika)
            "Politik-Talkshows im TV – Talk-Kritik",  # Kritika TV talkshow
            "Breaking News",                       # Právě se stalo (může být cokoli)

            # ═══ EKONOMIKA ═══
            "Wirtschaft",                          # Ekonomika
            "Konjunktur",                          # Hospodářský cyklus
            "Börse",                               # Burza
            "Aktien",                              # Akcie

            # ═══ SOCIÁLNÍ / DŮCHODY ═══
            "Rente",                               # Důchod
            "Rentner",                             # Důchodci
            "Altersvorsorge",                      # Důchodové zabezpečení
            "Altersarmut",                         # Chudoba ve stáří

            # ═══ ZDRAVÍ ═══
            "Pflege",                              # Péče (o seniory/nemocné)
            "Pflegeversicherung",                  # Pojištění péče
            "Gesundheit",                          # Zdraví
            "Krankenkassen",                       # Zdravotní pojišťovny
            "Gesetzliche Krankenkassen",           # Zákonné zdravotní pojišťovny
            "Coronavirus",                         # COVID-19
            "Pandemie",                            # Pandemie

            # ═══ VOJENSTVÍ / KONFLIKTY ═══
            "Krieg",                               # Válka
            "Waffen",                              # Zbraně
            "Drohne",                              # Drony
            "Militär",                             # Armáda
            "NATO",                                # NATO
            "Bundeswehr",                          # Německá armáda
            "KSK",                                 # Speciální jednotky Bundeswehru

            # ═══ KRIMI / POLICIE ═══
            "Polizei",                             # Policie
            "Gewalt",                              # Násilí
            "Terroranschlag",                      # Teroristický útok
            "Spionage",                            # Špionáž
            "Islamismus",                          # Islamismus
            "Antisemitismus",                      # Antisemitismus
            "Juden",                               # Židé

            # ═══ PROTESTY / NEPOKOJE ═══
            "demonstrationen",                     # Demonstrace
            "proteste",                            # Protesty
            "randale",                             # Výtržnosti
            "Linksextremismus",                    # Levicový extremismus
            "Ausschreitungen",                     # Nepokoje
            "plünderungen",                        # Rabování
            "Krawalle",                            # Výtržnosti (hovorově)

            # ═══ VOLBY ═══
            "Wahlen",                              # Volby obecně
            "US-Wahlen",                           # Americké volby
            #"US-Wahlkampf",                        # Americká volební kampaň
            #"Midterm-Wahlen",                      # Midterm volby (USA)
            #"Bundeswahlen",                        # Spolkové volby (Německo)
            #"Landtagswahlen Sachsen-Anhalt",       # Zemské volby Sasko-Anhaltsko
            #"Präsidentschaftswahl",                # Prezidentské volby
            "Parteien Israel",                     # Izraelské strany
            "Wahlen international",                # Volby v zahraničí

            # ═══ MIGRACE ═══
            "migration",                           # Migrace
            "illegale Migration",                  # Nelegální migrace
            "asyl",                                # Azyl
            "Flüchtling",                          # Uprchlík
            "Flüchtlingskrise",                    # Uprchlická krize
            "Abschiebung",                         # Deportace
            "Afghanistan",                         # Afghánistán
            "Kabul",                               # Kábul

            # ═══ ZAHRANIČÍ — KONFLIKTY ═══
            "Ukraine-Konflikt",                    # Ukrajinský konflikt
            "Ukraine",                             # Ukrajina
            "Russland",                            # Rusko
            "Israel",                              # Izrael
            "Nahost-Konflikt",                     # Blízkovýchodní konflikt
            "Gaza-Streifen",                       # Pásmo Gazy
            "Gaza",                                # Gaza
            "Hamas",                               # Hamás
            "Iran",                                # Írán

            # ═══ ZAHRANIČÍ — ZEMĚ ═══
            # Pozor: "USA", "China", "Frankreich" jsou hodně široké.
            # Pokud chceš jen politiku, můžeš je vyhodit.
            #"USA",                                 # Spojené státy
            #"Brasilien",                           # Brazílie
            #"Serbien",                             # Srbsko
            #"Balkan",                              # Balkán
            #"Belgrad",                             # Bělehrad
            "China",                               # Čína
            "Frankreich",                          # Francie

            # ═══ OSOBY (BILD je dává jako kategorie) ═══
            # BILD označuje články jmény politiků. Hodí se pro filtrování.
            #"Merz Friedrich",                      # Friedrich Merz (CDU, kancléř)
            #"Söder Markus",                        # Markus Söder (CSU, Bavorsko)
            #"Aigner Ilse",                         # Ilse Aigner (CSU)
            #"Klingbeil Lars",                      # Lars Klingbeil (SPD)
            #"Klöckner Julia",                      # Julia Klöckner (CDU)
            #"Linnemann Carsten Dr.",               # Carsten Linnemann (CDU)
            #"Reiche Katherina",                    # Katherina Reiche (ministryně)
            #"Herrmann Joachim",                    # Joachim Herrmann (CSU, Bavorsko)
            # "Weidel Alice",                        # Alice Weidel (AfD)
            "Trump Donald",                        # Donald Trump (USA)
            "Netanjahu Benjamin",                  # Benjamin Netanjahu (Izrael)
            #"Bolsonaro Jair",                      # Jair Bolsonaro (Brazílie)
            "da Silva Luiz Inacio Lula",           # Lula da Silva (Brazílie)
            "Selenski Wolodymyr",                  # Zelenskyj (Ukrajina)
            "Steinmeier Dr. Frank-Walter",         # Steinmeier (německý prezident)
            "Emmanuel Macron",                     # Macron (Francie)

            # ═══ STRANY ═══
            "SPD",                                 # Sociální demokraté
            "CDU",                                 # Křesťanští demokraté
            "CSU",                                 # Křesťanští sociálové (Bavorsko)
            "FDP",                                 # Svobodní demokraté
            "Die Linke Berlin",                    # Levice Berlín
            "die Linke",                           # Levice
            "Alternative für Deutschland",         # AfD
            "Demokraten",                          # Demokraté (USA)
            "Republican Party",                    # Republikáni (USA)
            "Democratic Party",                    # Demokraté (USA)
            "Likud",                               # Likud (Izrael)

            # ═══ REGIONY ═══
            # Pozor: "Berlin" propustí VŠECHNO z Berlína.
            # Pokud chceš jen politiku, vyhoď ho.
            #"Berlin",                              # Berlín
            #"Berlin-Wahl",                         # Berlínské volby

            # ═══ OSTATNÍ TÉMATA ═══
            "Bürokratie",                          # Byrokracie
        ],
    },

    # ═══════════════════════════════════════════════════════
    # ZAHRANIČNÍ ZPRAVODAJSTVÍ
    # ═══════════════════════════════════════════════════════
    "theguardian.com": {
        "url": "https://www.theguardian.com/world/rss",
        "type": "news",
        "enabled": True,
        "template": "standard",
        "allow": [
            "world news", "us news", "uk news",
            "europe", "european union", "africa", "americas",
            "asia pacific", "middle east and north africa",
            "south and central asia", "australia news",
            "politics", "us politics", "australian politics",
            "business", "economics",
            "technology", "environment", "health",
        ],
    },
    "aljazeera.com": {
        "url": "https://www.aljazeera.com/xml/rss/all.xml",
        "type": "news",
        "enabled": True,
        "template": "standard",
        "allow": ["news", "news analysis"],
    },
    "politico.eu": {
        "url": "https://www.politico.eu/feed/",
        "type": "news",
        "enabled": True,
        "template": "standard",
        "allow": [
            "politics", "policy", "defense", "financial services",
            "competition and industrial policy", "energy and climate",
            "energy and climate uk", "mobility", "sustainability",
            "trade", "health", "technology",
        ],
    },
    "politico.com": {
        "url": "https://rss.politico.com/politics-news.xml",
        "type": "news",
        "enabled": True,
        "template": "standard",
        "allow": ["politics", "congress", "white house"],
    },

    # ═══════════════════════════════════════════════════════
    # SEVERSKÉ A POBALTSKÉ ZPRAVODAJSTVÍ
    # ═══════════════════════════════════════════════════════
    "yle.fi": {
        "url": "https://yle.fi/rss/uutiset/paauutiset",
        "type": "news",
        "enabled": True,
        "template": "standard",
        "allow": [
            "kotimaa", "politiikka", "talous", "työllisyys", "työttömyys",
            "ulkomaat", "venäjän hyökkäys", "ukraina", "venäjä", "nato",
            "euroopan unioni", "ruotsi", "tanska", "grönlanti", "italia",
            "turvallisuus", "maanpuolustus", "asepalvelus", "suojelupoliisi",
            "venäjän pakotteet", "sodat", "arktinen alue", "arktinen yhteistyö",
            "mielenosoitukset", "mellakat", "lakot", "onnettomuudet", "tulipalot",
        ],
    },
    "svt.se": {
        "url": "https://www.svt.se/nyheter/rss.xml",
        "type": "news",
        "enabled": True,
        "template": "standard",
        "allow": None,
    },
    "nrk.no": {
        "url": "https://www.nrk.no/nyheter/rss.xml",
        "type": "news",
        "enabled": True,
        "template": "standard",
        "allow": [
            "norge", "politikk", "politikk og samfunn", "økonomi",
            "regjeringen støre", "arbeidsliv", "helse",
            "urix", "krigen i ukraina", "russland", "usa", "europa",
            "eu", "brexit", "storbritannia", "island",
            "forsvar", "sikkerhet", "sikkerhet i nord", "nato",
            "kunstig intelligens (ki)", "datasenter", "internett, pc og mobil",
            "klima og miljø", "energi", "olje og gass", "samferdsel",
            "media i norge", "medier",
        ],
    },
    "dr.dk": {
        "url": "https://www.dr.dk/nyheder/service/feeds/allenyheder",
        "type": "news",
        "enabled": True,
        "template": "standard",
        "allow": None,
    },
    "lrt.lt": {
        "url": "https://www.lrt.lt/en/news-in-english?rss",
        "type": "news",
        "enabled": True,
        "template": "standard",
        "allow": ["news", "politics", "economy"],
    },
    "lsm.lv": {
        "url": "https://www.lsm.lv/rss/",
        "type": "news",
        "enabled": True,
        "template": "standard",
        "allow": None,
    },
    "err.ee": {
        "url": "https://news.err.ee/rss",
        "type": "news",
        "enabled": True,
        "template": "standard",
        "allow": ["news", "politics", "economy", "culture", "sport", "society"],
    },

    # ═══════════════════════════════════════════════════════
    # E-SHOPY (produktové feedy)
    # ═══════════════════════════════════════════════════════
    # Formát: "název": {
    #     "url": "...",
    #     "type": "shop",
    #     "enabled": True,
    #     "template": "standard",
    #     "allow": None,
    # },

    # ═══════════════════════════════════════════════════════
    # BLOGY / MAGAZÍNY
    # ═══════════════════════════════════════════════════════
    # Formát: "název": {
    #     "url": "...",
    #     "type": "blog",
    #     "enabled": True,
    #     "template": "standard",
    #     "allow": None,
    # },
}