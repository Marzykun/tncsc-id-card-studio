"""Snap misread taluk and district names to real Tamil Nadu place names (offline).

A reading is only changed when it is close to exactly one known name and is not already a
spelling variant of it (THIRUVARUR and TIRUVARUR are both left as written).
"""
from __future__ import annotations

import difflib
import re

# District -> taluks. shortcut: hand-typed list (Dec 2026), checked against the forms we have;
# add a taluk here when a correct reading is wrongly left unsnapped.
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
                     "KALVARAYAN HILLS"],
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
              "GANGAVALLI", "PETHANAICKENPALAYAM", "KADAYAMPATTI", "SALEM SOUTH", "SALEM WEST"],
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
DISTRICTS = sorted(TALUKS)
ALL_TALUKS = sorted({t for names in TALUKS.values() for t in names})


def _key(text: str) -> str:
    """Spelling skeleton: TH/T, OO/U, doubled letters and spaces don't distinguish places."""
    s = re.sub(r"[^A-Z]", "", text.upper()).replace("H", "").replace("OO", "U")
    return re.sub(r"(.)\1+", r"\1", s)


def snap(value: str, names: list[str]) -> str:
    """The known name `value` was meant to be, or `value` unchanged when unsure."""
    key = _key(value)
    if len(key) < 4:
        return value
    keys = {name: _key(name) for name in names}
    if key in keys.values():
        return value  # already a real name, maybe spelt differently: keep the operator's spelling
    scored = sorted(((difflib.SequenceMatcher(None, key, k).ratio(), n) for n, k in keys.items()), reverse=True)
    best, runner_up = scored[0], scored[1] if len(scored) > 1 else (0, "")
    return best[1] if best[0] >= 0.8 and best[0] - runner_up[0] >= 0.08 else value


PLACES = sorted(set(DISTRICTS) | {t for t in ALL_TALUKS if " " not in t and "." not in t})
# Street/village lines are left alone: villages like KETHARIMANGALAM sit too close to taluk names.
PLACE_FIELDS = ("address_taluk", "address_district")


def snap_record(record: dict) -> list[str]:
    """Snap each long word of taluk/district to a known place name; returns changed fields."""
    changed = []
    for field in PLACE_FIELDS:
        old = record.get(field, "")
        # A lone + or | inside a word is a misread letter (PATTOKKOT+AI).
        new = re.sub(r"[A-Z](?:[A-Z]|[+|](?=[A-Z])){5,}", lambda m: snap(m[0].replace("+", "").replace("|", ""), PLACES), old)
        if new != old:
            record[field] = new
            changed.append(field)
    return changed


if __name__ == "__main__":
    assert snap("MAYILADUTHURA1", DISTRICTS) == "MAYILADUTHURAI"
    assert snap("THIRUVARUR", DISTRICTS) == "THIRUVARUR"  # spelling variant, left alone
    assert snap("THANJAVOR", DISTRICTS) == "THANJAVUR"
    assert snap("NANNILAN", ALL_TALUKS) == "NANNILAM"
    assert snap("SIRKAL1", ALL_TALUKS) == "SIRKALI"
    assert snap("BANGALORE", DISTRICTS) == "BANGALORE"  # not close to anything: unchanged
    rec = {"address_line1": "NO 4 NORTH STREET", "address_line2": "KETHARIMANGALAM",
           "address_taluk": "PATTOKKOT+AI", "address_district": "NAGTAPATTINAM CT.K 8 D.T)"}
    assert snap_record(rec) == ["address_taluk", "address_district"], rec
    assert rec["address_taluk"] == "PATTUKKOTTAI" and rec["address_district"] == "NAGAPATTINAM CT.K 8 D.T)", rec
    assert rec["address_line2"] == "KETHARIMANGALAM", rec
    print("places self-check OK")
