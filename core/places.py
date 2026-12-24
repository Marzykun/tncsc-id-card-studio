"""Snap misread taluk and district names to real Tamil Nadu place names (offline).

A reading is only changed when it is close to exactly one known name and is not already a
spelling variant of it (THIRUVARUR and TIRUVARUR are both left as written).
"""
from __future__ import annotations

import difflib
import re

# District -> taluks, compared with Wikipedia's "List of revenue divisions of Tamil Nadu" (Dec 2026).
TALUKS = {
    "ARIYALUR": ["ARIYALUR", "SENDURAI", "UDAYARPALAYAM", "ANDIMADAM"],
    "CHENGALPATTU": ["CHENGALPATTU", "TAMBARAM", "PALLAVARAM", "VANDALUR", "THIRUPORUR", "TIRUKALUKUNDRAM",
                     "MADURANTAKAM", "CHEYYUR", "SHOLINGANALLUR"],
    "CHENNAI": ["AMINJIKARAI", "AYANAVARAM", "EGMORE", "GUINDY", "MADHAVARAM", "MADURAVOYAL", "MAMBALAM",
                "MYLAPORE", "PERAMBUR", "PURASAWALKAM", "TONDIARPET", "THIRUVOTTIYUR", "VELACHERY",
                "ALANDUR", "AMBATTUR", "SHOLINGANALLUR"],
    "COIMBATORE": ["COIMBATORE NORTH", "COIMBATORE SOUTH", "POLLACHI", "METTUPALAYAM", "SULUR", "ANNUR",
                   "VALPARAI", "KINATHUKADAVU", "MADUKKARAI", "PERUR", "ANAIMALAI"],
    "CUDDALORE": ["CUDDALORE", "CHIDAMBARAM", "KATTUMANNARKOIL", "VIRUDHACHALAM", "PANRUTI", "KURINJIPADI",
                  "TITTAKUDI", "BHUVANAGIRI", "SRIMUSHNAM", "VEPPUR"],
    "DHARMAPURI": ["DHARMAPURI", "HARUR", "PALACODE", "PENNAGARAM", "PAPPIREDDIPATTI", "KARIMANGALAM",
                   "NALLAMPALLI"],
    "DINDIGUL": ["DINDIGUL", "PALANI", "KODAIKANAL", "ODDANCHATRAM", "VEDASANDUR", "NATHAM", "NILAKOTTAI",
                 "ATHOOR", "GUJILIAMPARAI"],
    "ERODE": ["ERODE", "GOBICHETTIPALAYAM", "BHAVANI", "PERUNDURAI", "SATHYAMANGALAM", "ANTHIYUR",
              "KODUMUDI", "MODAKURICHI", "THALAVADI", "NAMBIYUR"],
    "KALLAKURICHI": ["KALLAKURICHI", "CHINNASALEM", "SANKARAPURAM", "ULUNDURPET", "TIRUKOILUR",
                     "KALVARAYAN HILLS", "VANAPURAM"],
    "KANCHEEPURAM": ["KANCHEEPURAM", "SRIPERUMBUDUR", "UTHIRAMERUR", "WALAJABAD", "KUNDRATHUR"],
    "KANNIYAKUMARI": ["AGASTHEESWARAM", "THOVALAI", "KALKULAM", "VILAVANCODE", "KILLIYOOR", "THIRUVATTAR"],
    "KARUR": ["KARUR", "ARAVAKURICHI", "KRISHNARAYAPURAM", "KULITHALAI", "MANMANGALAM", "KADAVUR", "PUGALUR"],
    "KRISHNAGIRI": ["KRISHNAGIRI", "HOSUR", "DENKANIKOTTAI", "POCHAMPALLI", "UTHANGARAI", "SHOOLAGIRI",
                    "BARGUR", "ANCHETTY"],
    "MADURAI": ["MADURAI NORTH", "MADURAI SOUTH", "MADURAI EAST", "MADURAI WEST", "MELUR", "PERAIYUR",
                "THIRUMANGALAM", "USILAMPATTI", "VADIPATTI", "KALLIKUDI", "THIRUPARANKUNDRAM"],
    "MAYILADUTHURAI": ["MAYILADUTHURAI", "SIRKALI", "KUTTALAM", "THARANGAMBADI"],
    "NAGAPATTINAM": ["NAGAPATTINAM", "KILVELUR", "THIRUKKUVALAI", "VEDARANYAM"],
    "NAMAKKAL": ["NAMAKKAL", "RASIPURAM", "TIRUCHENGODE", "PARAMATHI VELUR", "KOLLI HILLS", "SENTHAMANGALAM",
                 "KUMARAPALAYAM", "MOHANUR"],
    "NILGIRIS": ["UDHAGAMANDALAM", "COONOOR", "KOTAGIRI", "GUDALUR", "PANDALUR", "KUNDAH"],
    "PERAMBALUR": ["PERAMBALUR", "KUNNAM", "VEPPANTHATTAI", "ALATHUR"],
    "PUDUKKOTTAI": ["PUDUKKOTTAI", "ALANGUDI", "ARANTHANGI", "AVUDAIYARKOIL", "GANDARVAKOTTAI", "ILLUPPUR",
                    "KULATHUR", "MANAMELKUDI", "THIRUMAYAM", "PONNAMARAVATHI", "KARAMBAKUDI", "VIRALIMALAI"],
    "RAMANATHAPURAM": ["RAMANATHAPURAM", "PARAMAKUDI", "RAMESWARAM", "KAMUTHI", "MUDUKULATHUR", "THIRUVADANAI",
                       "KADALADI", "KILAKARAI", "RAJASINGAMANGALAM"],
    "RANIPET": ["RANIPET", "ARAKKONAM", "ARCOT", "WALAJAH", "NEMILI", "SHOLINGHUR", "KALAVAI"],
    "SALEM": ["SALEM", "ATTUR", "METTUR", "OMALUR", "SANKAGIRI", "VAZHAPADI", "YERCAUD", "EDAPPADI",
              "GANGAVALLI", "PETHANAICKENPALAYAM", "KADAYAMPATTI", "SALEM SOUTH", "SALEM WEST", "THALAIVASAL"],
    "SIVAGANGAI": ["SIVAGANGAI", "KARAIKUDI", "DEVAKOTTAI", "MANAMADURAI", "ILAYANGUDI", "THIRUPPATHUR",
                   "SINGAMPUNARI", "KALAYARKOIL", "TIRUPPUVANAM"],
    "TENKASI": ["TENKASI", "SANKARANKOVIL", "KADAYANALLUR", "SHENKOTTAI", "ALANGULAM", "VEERAKERALAMPUDUR",
                "SIVAGIRI", "THIRUVENGADAM"],
    "THANJAVUR": ["THANJAVUR", "KUMBAKONAM", "PATTUKKOTTAI", "ORATHANADU", "PAPANASAM", "PERAVURANI",
                  "THIRUVAIYARU", "THIRUVIDAIMARUDUR", "BUDALUR", "THIRUVONAM"],
    "THENI": ["THENI", "PERIYAKULAM", "BODINAYAKKANUR", "UTHAMAPALAYAM", "ANDIPATTI"],
    "THOOTHUKUDI": ["THOOTHUKUDI", "TIRUCHENDUR", "KOVILPATTI", "SRIVAIKUNTAM", "OTTAPIDARAM", "VILATHIKULAM",
                    "SATHANKULAM", "ETTAYAPURAM", "KAYATHAR", "ERAL"],
    "TIRUCHIRAPPALLI": ["TIRUCHIRAPPALLI", "SRIRANGAM", "LALGUDI", "MANACHANALLUR", "MANAPPARAI", "MUSIRI",
                        "THOTTIYAM", "THURAIYUR", "MARUNGAPURI", "THIRUVERUMBUR"],
    "TIRUNELVELI": ["TIRUNELVELI", "PALAYAMKOTTAI", "AMBASAMUDRAM", "CHERANMAHADEVI", "NANGUNERI",
                    "RADHAPURAM", "MANUR", "THISAYANVILAI"],
    "TIRUPATHUR": ["TIRUPATHUR", "VANIYAMBADI", "AMBUR", "NATRAMPALLI"],
    "TIRUPPUR": ["TIRUPPUR NORTH", "TIRUPPUR SOUTH", "AVINASHI", "DHARAPURAM", "KANGEYAM", "MADATHUKULAM",
                 "PALLADAM", "UDUMALAIPETTAI", "UTHUKKULI"],
    "TIRUVALLUR": ["TIRUVALLUR", "PONNERI", "GUMMIDIPOONDI", "UTHUKOTTAI", "TIRUTTANI", "PALLIPATTU",
                   "R.K.PET", "POONAMALLEE", "AVADI", "THIRUNINDRAVUR"],
    "TIRUVANNAMALAI": ["TIRUVANNAMALAI", "ARNI", "CHENGAM", "CHEYYAR", "POLUR", "VANDAVASI", "KALASAPAKKAM",
                       "THANDARAMPATTU", "VEMBAKKAM", "KILPENNATHUR", "JAMUNAMARATHUR", "CHETPET"],
    "TIRUVARUR": ["TIRUVARUR", "MANNARGUDI", "NANNILAM", "NEEDAMANGALAM", "THIRUTHURAIPOONDI", "KUDAVASAL",
                  "VALANGAIMAN", "KOOTHANALLUR", "MUTHUPETTAI"],
    "VELLORE": ["VELLORE", "GUDIYATHAM", "KATPADI", "ANAICUT", "PERNAMBUT", "K.V.KUPPAM"],
    "VILUPPURAM": ["VILUPPURAM", "TINDIVANAM", "GINGEE", "VANUR", "VIKRAVANDI", "MARAKKANAM", "KANDACHIPURAM",
                   "THIRUVENNAINALLUR", "MELMALAYANUR"],
    "VIRUDHUNAGAR": ["VIRUDHUNAGAR", "ARUPPUKKOTTAI", "SIVAKASI", "SRIVILLIPUTHUR", "RAJAPALAYAM", "SATTUR",
                     "TIRUCHULI", "KARIAPATTI", "VEMBAKOTTAI", "WATRAP"],
}
# Accepted other spellings: never "corrected" to the spelling above.
VARIANTS = """AMBASAMUDURAM AUNDIPATTI AVADAIYARKOIL CHINNASELAM ILAYANKUDI KALAIYARKOVIL KALLIGUDI KARIYAPATTI
KOVILPATTY MELMALAIYANUR ORATHANAD SANKARI SENDAMANGALAM SHENCOTTAI SIRKAZHI SRIVAIKUNDAM THANDARAMPET
THIRUCHENGODU THIRUCHIRAPALLI THIRUVIDAIMARUTHUR THOTTIAM TIRUKKOYILUR TISAIYANVILAI UDHAGAI UDUMALPET VALAPADY
VIKKIRAVANDI VRIDDACHALAM TANJORE TRICHY TUTICORIN""".split()
DISTRICTS = sorted(TALUKS)
ALL_TALUKS = sorted({t for names in TALUKS.values() for t in names})


def _key(text: str) -> str:
    """Spelling skeleton: TH/T, OO/U, doubled letters and spaces don't distinguish places."""
    s = re.sub(r"[^A-Z]", "", text.upper()).replace("H", "").replace("OO", "U")
    return re.sub(r"(.)\1+", r"\1", s)


def snap(value: str, names: list[str], cutoff: float = 0.8) -> str:
    """The known name `value` was meant to be, or `value` unchanged when unsure."""
    key = _key(value)
    if len(key) < 4:
        return value
    keys = {name: _key(name) for name in names}
    if key in keys.values() or key in map(_key, VARIANTS):
        return value  # already a real name, maybe spelt differently: keep the operator's spelling
    scored = sorted(((difflib.SequenceMatcher(None, key, k).ratio(), n) for n, k in keys.items()), reverse=True)
    best, runner_up = scored[0], scored[1] if len(scored) > 1 else (0, "")
    return best[1] if best[0] >= cutoff and best[0] - runner_up[0] >= 0.08 else value


PLACES = sorted(set(DISTRICTS) | {t for t in ALL_TALUKS if " " not in t and "." not in t})
# Street/village lines are left alone: villages like KETHARIMANGALAM sit too close to taluk names.
PLACE_FIELDS = ("address_taluk", "address_district")


def _known(value: str, names: list[str], cutoff: float = 0.8) -> str:
    """`value` as a place in `names` (snapped if misread), or "" when it is not one."""
    word = snap(re.sub(r"[^A-Z ]", "", value.upper()).strip(), names, cutoff)
    return word if _key(word) in {_key(n) for n in names} else ""


def _tidy(value: str) -> str:
    """Drop what is left of (TK)/(DT)/TALUK/DISTRICT labels: "THANJAVUR DISTRIE" -> "THANJAVUR"."""
    if _key(value) in map(_key, PLACES + VARIANTS):
        joined = value.replace(" ", "")  # CHIDAM BARAM; but MADURAI NORTH really is two words
        return joined if joined in PLACES else value
    match = re.match(r"([A-Z]{5,})\b(.*)", value)
    if match and _known(match[1], PLACES) and not re.search(r"\b(?!DIST|TALU)[A-Z]{5,}|\bEAST|\bWEST", match[2]):
        return match[1]
    # A pincode or its label (608:305, P1V) that landed here is not a place.
    return "" if re.fullmatch(r"[\d\W]*|P[I1L]?[NV]", value) else value


def _take_last(record: dict, names: list[str], cutoff: float = 0.8) -> str:
    """Remove and return a place written at the very end of the village line, e.g. "KUTTALAM, MAYILADUTHURAI"."""
    head, comma, tail = record["address_line2"].rpartition(",")
    place = _known(tail, names, cutoff) if comma and head.strip() else ""
    if place:
        record["address_line2"] = head.strip(" ,.-")
    return place


def snap_record(record: dict, confidence: dict | None = None) -> list[str]:
    """Clean taluk and district in place and fill a blank district; returns the changed fields.

    Every changed field drops below the Check threshold, so the operator still confirms it.
    """
    before = dict(record)
    for field in PLACE_FIELDS:
        # A lone + or | inside a word is a misread letter (PATTOKKOT+AI).
        record[field] = _tidy(re.sub(r"[A-Z](?:[A-Z]|[+|](?=[A-Z])){5,}",
                                     lambda m: snap(m[0].replace("+", "").replace("|", ""), PLACES), record[field]))
    if not record["address_district"]:
        taluk = record["address_taluk"]
        district = _known(taluk, DISTRICTS)
        if district and not _known(taluk, ALL_TALUKS):  # "..., CHENNAI": a district read into the taluk box
            record["address_district"], record["address_taluk"] = district, ""
        else:
            owners = [d for d, names in TALUKS.items() if taluk and _key(taluk) in map(_key, names)]
            record["address_district"] = _take_last(record, DISTRICTS, 0.75) or (owners[0] if len(owners) == 1 else "")
    if not record["address_taluk"]:
        record["address_taluk"] = _take_last(record, ALL_TALUKS)
    changed = [f for f in ("address_line2", *PLACE_FIELDS) if record[f] != before[f]]
    if confidence is not None:
        for field in changed:
            confidence[field] = min(confidence.get(field, 0.0), 0.9)
    return changed


if __name__ == "__main__":
    assert snap("MAYILADUTHURA1", DISTRICTS) == "MAYILADUTHURAI"
    assert snap("THIRUVARUR", DISTRICTS) == "THIRUVARUR"  # spelling variant, left alone
    assert snap("THANJAVOR", DISTRICTS) == "THANJAVUR"
    assert snap("NANNILAN", ALL_TALUKS) == "NANNILAM"
    assert snap("SIRKAL1", ALL_TALUKS) == "SIRKALI"
    assert snap("SIRKAZHI", ALL_TALUKS) == "SIRKAZHI"  # accepted spelling, left alone
    assert snap("BANGALORE", DISTRICTS) == "BANGALORE"  # not close to anything: unchanged
    rec = {"address_line1": "NO 4 NORTH STREET", "address_line2": "KETHARIMANGALAM",
           "address_taluk": "PATTOKKOT+AI", "address_district": "NAGTAPATTINAM CT.K 8 D.T)"}
    assert snap_record(rec) == ["address_taluk", "address_district"], rec
    assert rec["address_taluk"] == "PATTUKKOTTAI" and rec["address_district"] == "NAGAPATTINAM", rec
    assert rec["address_line2"] == "KETHARIMANGALAM", rec
    def tidy(line2, taluk, district):
        r = {"address_line2": line2, "address_taluk": taluk, "address_district": district}
        snap_record(r)
        return tuple(r.values())
    assert tidy("X", "THIRUVONAM -TALUK", "THANJAVUR DISTRIE") == ("X", "THIRUVONAM", "THANJAVUR")
    assert tidy("X", "CHIDAM BARAM", "608:305") == ("X", "CHIDAMBARAM", "CUDDALORE")
    assert tidy("X", "MADURAI NORTH", "MADURAI") == ("X", "MADURAI NORTH", "MADURAI")
    assert tidy("X", "MANNARGUDI", "") == ("X", "MANNARGUDI", "TIRUVARUR")  # district looked up from the taluk
    assert tidy("PERAMBUR", "CHENNAZ", "") == ("PERAMBUR", "", "CHENNAI")
    assert tidy("AREA, KUTTALAM, MAYILADURHNERI", "", "") == ("AREA", "KUTTALAM", "MAYILADUTHURAI")
    assert tidy("KETHARIMANGALAM", "", "NAGAPATTINAM") == ("KETHARIMANGALAM", "", "NAGAPATTINAM")
    assert tidy("X", "PONNIAMAN MEDU. RED HILLS", "") == ("X", "PONNIAMAN MEDU. RED HILLS", "")  # nothing thrown away
    low = {"address_district": .99}
    snap_record({"address_line2": "X", "address_taluk": "SIRKALI", "address_district": ""}, low)
    assert low["address_district"] < .96  # looked up, not read: must show Check
    print("places self-check OK")
