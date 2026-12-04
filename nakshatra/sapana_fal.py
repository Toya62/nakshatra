"""Classical Vedic & Nepali Sapana Fal (Swapna Shastra — Dream Interpretation).

Provides bilingual (English & Nepali) classical dream symbol meanings grounded
in Swapna Adhyaya and traditional Nepali Panchanga folklore.
"""

from __future__ import annotations

from typing import Any

SAPANA_ENTRIES: tuple[dict[str, Any], ...] = (
    {
        "id": "clear-water",
        "category": "nature",
        "polarity": "auspicious",
        "title_en": "Clear Flowing Water / River",
        "title_ne": "सफा बगिरहेको पानी वा नदी",
        "keywords": ["water", "river", "pond", "stream", "पानी", "नदी", "जलाशय"],
        "meaning_en": "Signifies mental clarity, steady prosperity, and upcoming auspicious news or travel.",
        "meaning_ne": "मानसिक शान्ति, धनलाभ, शुभ समाचार तथा सफल यात्राको संकेत मानिन्छ।",
        "source": "Swapna Shastra",
    },
    {
        "id": "muddy-water",
        "category": "nature",
        "polarity": "cautionary",
        "title_en": "Muddy or Flooded Water",
        "title_ne": "धमिलो पानी वा बाढी",
        "keywords": ["muddy", "flood", "dirty water", "धमिलो", "बाढी"],
        "meaning_en": "Suggests temporary emotional confusion or obstacles; advise calm deliberation before major decisions.",
        "meaning_ne": "अस्थायी मानसिक अलमल वा कार्यमा सानो अवरोधको संकेत; धैर्यपूर्वक निर्णय लिनु उचित हुन्छ।",
        "source": "Swapna Shastra",
    },
    {
        "id": "snake",
        "category": "animals",
        "polarity": "mixed",
        "title_en": "Snake (Sarpa Darshan)",
        "title_ne": "सर्प देख्नु (सर्प दर्शन)",
        "keywords": ["snake", "serpent", "cobra", "sarpa", "सर्प", "नाग"],
        "meaning_en": "Seeing a calm or coiled cobra indicates hidden wealth, ancestral blessings, or spiritual awakening; being chased warns of rivals.",
        "meaning_ne": "शान्त नाग वा सर्प देख्नु गुप्त धनप्राप्ति र कुलदेवताको कृपाको संकेत हो; लखेटेको देखेमा शत्रुबाट सजग रहनुपर्छ।",
        "source": "Brihat Swapna Phala",
    },
    {
        "id": "elephant",
        "category": "animals",
        "polarity": "auspicious",
        "title_en": "White or Adorned Elephant",
        "title_ne": "सेतो वा शृङ्गारिएको हात्ती",
        "keywords": ["elephant", "gaja", "हात्ती", "ऐरावत"],
        "meaning_en": "Highly auspicious symbol of royalty, Lakshmi's grace, promotion, and family honor.",
        "meaning_ne": "अत्यन्त शुभ मानिन्छ; लक्ष्मी कृपा, पदोन्नति, सम्मान र पारिवारिक समृद्धिको संकेत हो।",
        "source": "Matsya Purana",
    },
    {
        "id": "cow",
        "category": "animals",
        "polarity": "auspicious",
        "title_en": "Cow or Calf (Gau Darshan)",
        "title_ne": "गाई वा बाच्छा देख्नु",
        "keywords": ["cow", "calf", "milk", "गाई", "बाच्छा", "दूध"],
        "meaning_en": "Indicates domestic harmony, nourishment, fulfillment of wishes, and ancestral peace.",
        "meaning_ne": "घरपरिवारमा सुख-शान्ति, मनोकामना सिद्धि र समृद्धिको शुभ संकेत हो।",
        "source": "Swapna Shastra",
    },
    {
        "id": "temple-deity",
        "category": "spiritual",
        "polarity": "auspicious",
        "title_en": "Temple, Deity, or Idol Worship",
        "title_ne": "मन्दिर वा देव-दर्शन",
        "keywords": ["temple", "god", "deity", "shiva", "vishnu", "devi", "मन्दिर", "भगवान", "शिव", "देवी"],
        "meaning_en": "Signifies divine protection, release from long-standing anxiety, and dharmic progress.",
        "meaning_ne": "ईश्वरीय कृपा, दीर्घकालीन चिन्ताबाट मुक्ति तथा धर्म-कर्ममा प्रगतिको द्योतक हो।",
        "source": "Agni Purana",
    },
    {
        "id": "lotus",
        "category": "nature",
        "polarity": "auspicious",
        "title_en": "Blooming Lotus Flower",
        "title_ne": "फुलेको कमलको फूल",
        "keywords": ["lotus", "flower", "kamal", "कमल", "फूल"],
        "meaning_en": "Denotes wisdom, academic success, artistic recognition, and spiritual purity.",
        "meaning_ne": "विद्या, बुद्धि, मान-सम्मान र आध्यात्मिक शुद्धता वृद्धिको संकेत हो।",
        "source": "Swapna Shastra",
    },
    {
        "id": "climbing-mountain",
        "category": "daily",
        "polarity": "auspicious",
        "title_en": "Climbing a Mountain or Hill",
        "title_ne": "पहाड वा शिखर चढ्नु",
        "keywords": ["mountain", "hill", "climb", "peak", "पहाड", "हिमाल", "चढ्नु"],
        "meaning_en": "Foretells steady rise in career, overcoming resistance, and achieving long-term goals.",
        "meaning_ne": "मेहनतले करियरमा उच्च सफलता, लक्ष्य प्राप्ति र अवरोध पार गर्ने संकेत हो।",
        "source": "Nepali Swapna Vichar",
    },
    {
        "id": "falling",
        "category": "daily",
        "polarity": "cautionary",
        "title_en": "Falling from Height",
        "title_ne": "उचाइबाट खस्नु",
        "keywords": ["falling", "fall", "cliff", "खस्नु", "लड्नु"],
        "meaning_en": "Reflects subconscious fear of instability or sudden change; advises grounding and caution in finances.",
        "meaning_ne": "अवचेतन मनको असुरक्षा वा आर्थिक/व्यावसायिक विषयमा सतर्क रहनुपर्ने संकेत हो।",
        "source": "Swapna Shastra",
    },
    {
        "id": "flying",
        "category": "daily",
        "polarity": "auspicious",
        "title_en": "Flying Effortlessly in the Sky",
        "title_ne": "आकाशमा सहजै उड्नु",
        "keywords": ["flying", "sky", "wings", "उड्नु", "आकाश"],
        "meaning_en": "Indicates freedom from burdens, foreign travel, or sudden upliftment in status.",
        "meaning_ne": "बन्धनबाट मुक्ति, विदेश यात्रा वा जीवनमा नयाँ उचाइ प्राप्तिको संकेत हो।",
        "source": "Swapna Shastra",
    },
    {
        "id": "fire-lamp",
        "category": "spiritual",
        "polarity": "auspicious",
        "title_en": "Lit Oil Lamp (Diyo) or Sacred Fire",
        "title_ne": "बलेको दियो वा हवन अग्नि",
        "keywords": ["lamp", "diyo", "fire", "flame", "दियो", "आगो", "बत्ती"],
        "meaning_en": "Bright, steady flame heralds health, clarity, and removal of household negativity.",
        "meaning_ne": "तेजिलो बलेको दियो देख्नु आरोग्य, ज्ञान र घरमा सकारात्मक ऊर्जा वृद्धिको संकेत हो।",
        "source": "Grihya Sutra",
    },
    {
        "id": "gold-silver",
        "category": "daily",
        "polarity": "auspicious",
        "title_en": "Receiving Gold or Ornaments",
        "title_ne": "सुन वा गरगहना प्राप्त गर्नु",
        "keywords": ["gold", "silver", "jewelry", "ornament", "सुन", "चाँदी", "गहना"],
        "meaning_en": "Traditionally indicates auspicious ceremonies, wealth gain, or recognition.",
        "meaning_ne": "माङ्गलिक कार्य, धन-सम्पत्ति वृद्धि वा सम्मान प्राप्तिको शुभ संकेत मानिन्छ।",
        "source": "Nepali Swapna Vichar",
    },
    {
        "id": "tooth-falling",
        "category": "daily",
        "polarity": "cautionary",
        "title_en": "Losing or Breaking Teeth",
        "title_ne": "दाँत झर्नु वा भाँचिनु",
        "keywords": ["teeth", "tooth", "दाँत"],
        "meaning_en": "Cautionary sign regarding family health, speech restraint, or stress; perform morning charity/prayer.",
        "meaning_ne": "परिवारको स्वास्थ्य वा बोली-व्यवहारमा सावधानी अपनाउनुपर्ने संकेत; बिहान इष्टदेवको स्मरण र दान शुभ हुन्छ।",
        "source": "Swapna Shastra",
    },
    {
        "id": "rain",
        "category": "nature",
        "polarity": "auspicious",
        "title_en": "Gentle Rain",
        "title_ne": "शीतल वर्षा हुनु",
        "keywords": ["rain", "monsoon", "वर्षा", "पानी पर्नु"],
        "meaning_en": "Symbolizes emotional renewal, agricultural/financial abundance, and cooling of conflicts.",
        "meaning_ne": "मनको शान्ति, अन्न-धन समृद्धि र पुराना विवाद शान्त हुने शुभ संकेत हो।",
        "source": "Swapna Shastra",
    },
    {
        "id": "sun-moon",
        "category": "spiritual",
        "polarity": "auspicious",
        "title_en": "Bright Sun or Full Moon",
        "title_ne": "तेजिलो सूर्य वा पूर्णिमाको चन्द्रमा",
        "keywords": ["sun", "moon", "full moon", "सूर्य", "चन्द्रमा", "पूर्णिमा"],
        "meaning_en": "Full Moon brings mental bliss and maternal blessings; rising Sun signifies authority and vitality.",
        "meaning_ne": "पूर्ण चन्द्रमाले मानसिक आनन्द र मातृकृपा तथा उदाउँदो सूर्यले तेज, स्वास्थ्य र राजकीय सम्मान दिन्छ।",
        "source": "Brihat Samhita",
    },
    {
        "id": "ancestors",
        "category": "spiritual",
        "polarity": "mixed",
        "title_en": "Deceased Ancestors (Pitri)",
        "title_ne": "दिवङ्गत पितृहरू देखिनु",
        "keywords": ["ancestor", "pitri", "grandparent", "पितृ", "पूर्खा"],
        "meaning_en": "Smiling ancestors bless the lineage; silent or asking for food suggests performing Shraddha or charity.",
        "meaning_ne": "प्रसन्न पितृ देख्नु कुलको कल्याणको संकेत हो; मौन वा भोजन मागेको देखेमा तर्पण/दान गर्नु शुभ हुन्छ।",
        "source": "Garuda Purana",
    },
    {
        "id": "mirror",
        "category": "daily",
        "polarity": "mixed",
        "title_en": "Looking into a Clear Mirror",
        "title_ne": "सफा ऐनामा अनुहार हेर्नु",
        "keywords": ["mirror", "reflection", "ऐना"],
        "meaning_en": "Seeing a clear reflection indicates self-awareness and truth; a cracked mirror advises caution.",
        "meaning_ne": "सफा ऐनाले आत्मज्ञान र सत्य बोध गराउँछ; फुटेको ऐना देखेमा सजग रहनुपर्छ।",
        "source": "Swapna Shastra",
    },
    {
        "id": "wedding-procession",
        "category": "daily",
        "polarity": "mixed",
        "title_en": "Wedding or Festive Celebration",
        "title_ne": "विवाह वा उत्सव देख्नु",
        "keywords": ["wedding", "marriage", "festival", "विवाह", "उत्सव"],
        "meaning_en": "Signifies major life transition or new responsibilities; keep plans grounded.",
        "meaning_ne": "जीवनमा नयाँ जिम्मेवारी वा परिवर्तनको संकेत मानिन्छ।",
        "source": "Nepali Swapna Vichar",
    },
    {
        "id": "horse",
        "category": "animals",
        "polarity": "auspicious",
        "title_en": "Galloping White Horse",
        "title_ne": "दौडिरहेको सेतो घोडा",
        "keywords": ["horse", "riding", "घोडा"],
        "meaning_en": "Represents swift progress, courage, and success in competitive endeavors.",
        "meaning_ne": "तीव्र प्रगति, साहस र प्रतिस्पर्धामा विजय प्राप्तिको संकेत हो।",
        "source": "Swapna Shastra",
    },
    {
        "id": "books-scripture",
        "category": "spiritual",
        "polarity": "auspicious",
        "title_en": "Reading Sacred Books / Manuscripts",
        "title_ne": "धार्मिक पुस्तक वा शास्त्र पढ्नु",
        "keywords": ["book", "scripture", "vedas", "पुस्तक", "शास्त्र", "ग्रन्थ"],
        "meaning_en": "Indicates intellectual clarity, Guru's blessings, and success in learning or teaching.",
        "meaning_ne": "ज्ञान वृद्धि, गुरुकृपा र अध्ययन-अध्यापनमा सफलताको शुभ संकेत हो।",
        "source": "Swapna Shastra",
    },
)


def search_sapana_fal(
    query: str | None = None,
    category: str | None = None,
) -> list[dict[str, Any]]:
    """Filter classical Sapana Fal entries by bilingual query and/or category/polarity."""
    q = (query or "").strip().lower()
    cat = (category or "").strip().lower()

    results: list[dict[str, Any]] = []
    for entry in SAPANA_ENTRIES:
        if cat and cat != "all":
            if entry["category"].lower() != cat and entry["polarity"].lower() != cat:
                continue
        if q:
            haystack = " ".join(
                [
                    entry["title_en"],
                    entry["title_ne"],
                    entry["meaning_en"],
                    entry["meaning_ne"],
                    *entry["keywords"],
                ]
            ).lower()
            if q not in haystack:
                continue
        results.append(dict(entry))
    return results
