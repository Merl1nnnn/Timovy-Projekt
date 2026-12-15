'use strict';

const analystMessages = {
  en: {
    analystTitle: 'SkillMiner AI Analyst', analystDemandTitle: 'Demand analysis — {skill}',
    analystDatasetScope: 'Entire dataset', analystDashboardScope: 'Dashboard selection',
    analystSnapshot: 'Snapshot: {date}', analystCollection: 'Recorded collection: {from} – {to}',
    analystSummary: '{skill} appears in {count} of {total} eligible postings in this sample.',
    analystEmployers: 'Unique employers', analystRelatedTech: 'Related technologies',
    analystTypedOnly: 'Includes technologies with a known type.', analystTypesMissing: 'Skill types are unavailable; showing related skills.',
    analystRequiredOnly: 'Required only', analystNiceOnly: 'Nice to have only', analystBoth: 'Both lists',
    analystLevelOrigin: 'Source of posting level', analystLevelTitle: 'Explicit in title', analystLevelExperience: 'Derived from experience',
    analystRelatedConclusion: '{skill} co-occurs most frequently among the displayed skills ({count} postings).',
    analystZero: 'No eligible postings mention this skill in the sample.', analystEmptyScope: 'The contextual sample has no eligible postings.',
    analystCoverage: 'These figures describe the collected portal data. Countries are not recorded; foreign or unknown locations may be included. Publication coverage is incomplete.',
    analystQuality: '{excluded} contextual postings excluded by quality rules; {target} mention the target skill. Eligibility is not human verification.',
    analystSourceList: 'View source postings ({n})'
  },
  sk: {
    analystTitle: 'SkillMiner AI Analyst', analystDemandTitle: 'Analýza dopytu — {skill}',
    analystDatasetScope: 'Celý súbor', analystDashboardScope: 'Výber dashboardu',
    analystSnapshot: 'Snímka: {date}', analystCollection: 'Zaznamenaný zber: {from} – {to}',
    analystSummary: '{skill} sa spomína v {count} z {total} zahrnutých ponúk v tejto vzorke.',
    analystEmployers: 'Unikátni zamestnávatelia', analystRelatedTech: 'Súvisiace technológie',
    analystTypedOnly: 'Zahrnuté sú technológie so známym typom.', analystTypesMissing: 'Typy nie sú dostupné; zobrazujú sa súvisiace zručnosti.',
    analystRequiredOnly: 'Len požadovaná', analystNiceOnly: 'Len výhodou', analystBoth: 'V oboch zoznamoch',
    analystLevelOrigin: 'Zdroj určenia úrovne', analystLevelTitle: 'Uvedená v názve', analystLevelExperience: 'Odvodená z praxe',
    analystRelatedConclusion: '{skill} je najčastejšia zo zobrazených súvisiacich zručností ({count} ponúk).',
    analystZero: 'V zahrnutej vzorke sa zručnosť nevyskytuje.', analystEmptyScope: 'Po uplatnení kontextu nie sú dostupné zahrnuté ponuky.',
    analystCoverage: 'Údaje opisujú zozbierané ponuky portálu. Krajina nie je evidovaná; môžu zahŕňať zahraničné alebo neznáme lokality. Dátumy zverejnenia sú neúplné.',
    analystQuality: '{excluded} ponúk z kontextu bolo vylúčených kontrolou kvality; {target} spomína cieľovú zručnosť. Zahrnutie neznamená ľudské overenie.',
    analystSourceList: 'Zobraziť zdrojové ponuky ({n})'
  },
  uk: {
    analystTitle: 'SkillMiner AI Analyst', analystDemandTitle: 'Аналіз попиту — {skill}',
    analystDatasetScope: 'Увесь набір', analystDashboardScope: 'Вибірка dashboard',
    analystSnapshot: 'Знімок: {date}', analystCollection: 'Зафіксований збір: {from} – {to}',
    analystSummary: '{skill} згадується в {count} із {total} включених вакансій цієї вибірки.',
    analystEmployers: 'Унікальні роботодавці', analystRelatedTech: 'Супутні технології',
    analystTypedOnly: 'Включено технології з відомим типом.', analystTypesMissing: 'Типи недоступні, показано супутні навички.',
    analystRequiredOnly: 'Лише обов’язкова', analystNiceOnly: 'Лише бажана', analystBoth: 'В обох списках',
    analystLevelOrigin: 'Джерело визначення рівня', analystLevelTitle: 'Вказано в назві', analystLevelExperience: 'Визначено за досвідом',
    analystRelatedConclusion: '{skill} найчастіше трапляється серед показаних супутніх навичок ({count} вакансій).',
    analystZero: 'У включеній вибірці немає згадок цієї навички.', analystEmptyScope: 'Після контекстних фільтрів немає включених вакансій.',
    analystCoverage: 'Числа описують зібрані дані порталу. Країна не записана; можливі закордонні або невідомі локації. Дати публікації неповні.',
    analystQuality: '{excluded} вакансій із контексту відсіяно за правилами якості; {target} згадують цільову навичку. Включення не означає людську перевірку.',
    analystSourceList: 'Показати вакансії з джерелами ({n})'
  },
  cs: {
    analystTitle: 'SkillMiner AI Analyst', analystDemandTitle: 'Analýza poptávky — {skill}',
    analystDatasetScope: 'Celá sada', analystDashboardScope: 'Výběr dashboardu',
    analystSnapshot: 'Snímek: {date}', analystCollection: 'Zaznamenaný sběr: {from} – {to}',
    analystSummary: '{skill} je uvedeno v {count} z {total} zahrnutých nabídek této vzorky.',
    analystEmployers: 'Unikátní zaměstnavatelé', analystRelatedTech: 'Související technologie',
    analystTypedOnly: 'Zahrnuty jsou technologie se známým typem.', analystTypesMissing: 'Typy nejsou dostupné; zobrazeny jsou související dovednosti.',
    analystRequiredOnly: 'Pouze požadovaná', analystNiceOnly: 'Pouze výhodou', analystBoth: 'V obou seznamech',
    analystLevelOrigin: 'Zdroj určení úrovně', analystLevelTitle: 'Uvedena v názvu', analystLevelExperience: 'Odvozena z praxe',
    analystRelatedConclusion: '{skill} je nejčastější ze zobrazených souvisejících dovedností ({count} nabídek).',
    analystZero: 'V zahrnutém vzorku se dovednost nevyskytuje.', analystEmptyScope: 'Po použití kontextu nejsou zahrnuté nabídky.',
    analystCoverage: 'Údaje popisují shromážděné nabídky portálu. Země není evidována; mohou zahrnovat zahraniční či neznámé lokality. Data zveřejnění jsou neúplná.',
    analystQuality: '{excluded} nabídek bylo vyloučeno kontrolou kvality; {target} uvádí cílovou dovednost. Zahrnutí neznamená lidské ověření.',
    analystSourceList: 'Zobrazit zdrojové nabídky ({n})'
  },
  de: {
    analystTitle: 'SkillMiner AI Analyst', analystDemandTitle: 'Nachfrageanalyse — {skill}',
    analystDatasetScope: 'Gesamter Datensatz', analystDashboardScope: 'Dashboard-Auswahl',
    analystSnapshot: 'Datenstand: {date}', analystCollection: 'Erfasster Zeitraum: {from} – {to}',
    analystSummary: '{skill} erscheint in {count} von {total} berücksichtigten Stellen.',
    analystEmployers: 'Eindeutige Arbeitgeber', analystRelatedTech: 'Verwandte Technologien',
    analystTypedOnly: 'Technologien mit bekanntem Typ.', analystTypesMissing: 'Typen fehlen; verwandte Kompetenzen werden angezeigt.',
    analystRequiredOnly: 'Nur erforderlich', analystNiceOnly: 'Nur wünschenswert', analystBoth: 'In beiden Listen',
    analystLevelOrigin: 'Herkunft der Erfahrungsstufe', analystLevelTitle: 'Im Titel genannt', analystLevelExperience: 'Aus Erfahrung abgeleitet',
    analystRelatedConclusion: '{skill} tritt unter den gezeigten verwandten Kompetenzen am häufigsten auf ({count} Stellen).',
    analystZero: 'Keine berücksichtigte Stelle nennt diese Kompetenz.', analystEmptyScope: 'Keine berücksichtigten Stellen nach Kontextfilterung.',
    analystCoverage: 'Die Zahlen beschreiben die erfassten Portalangebote. Das Land ist nicht erfasst; ausländische oder unbekannte Orte können enthalten sein. Veröffentlichungsdaten sind unvollständig.',
    analystQuality: '{excluded} Stellen wurden durch Qualitätsregeln ausgeschlossen; {target} nennen die Zielkompetenz. Berücksichtigung bedeutet keine menschliche Prüfung.',
    analystSourceList: 'Quellstellen anzeigen ({n})'
  }
};
for (const [lang, messages] of Object.entries(analystMessages)) Object.assign(MESSAGES[lang], messages);

const analystRankingMessages = {
  en: {
    analystRankTitle: 'Top {n} — {category}', analystRankAll: 'All skills', analystRankTech: 'Technologies',
    analystRankLanguage: 'Human languages', analystRankSoft: 'Soft skills', analystRankSkill: 'Skill',
    analystRankStatus: '{n} ranked skills', analystRankSample: '{n} eligible postings; showing {shown} of {available} distinct skills in this category.',
    analystRankLeading: '{skill} leads the displayed ranking: {n} postings ({share} of the sample).',
    analystRankOverlap: 'Each posting counts once per skill. Required and optional counts may overlap; select a skill to inspect its source postings.',
    analystRankTypes: '{known} distinct skills have a known type; {unknown} are untyped or have conflicting types. Category rankings omit the latter.',
    analystRankEmpty: 'No eligible skills match this category.', analystRankQuality: '{excluded} contextual postings excluded by quality rules. Eligibility is not human verification.'
  },
  sk: {
    analystRankTitle: 'Top {n} — {category}', analystRankAll: 'Všetky zručnosti', analystRankTech: 'Technológie',
    analystRankLanguage: 'Prirodzené jazyky', analystRankSoft: 'Mäkké zručnosti', analystRankSkill: 'Zručnosť',
    analystRankStatus: '{n} zručností v rebríčku', analystRankSample: '{n} zahrnutých ponúk; zobrazených {shown} z {available} unikátnych zručností v kategórii.',
    analystRankLeading: '{skill} vedie v zobrazenom rebríčku: {n} ponúk ({share} vzorky).',
    analystRankOverlap: 'Každá ponuka sa pre zručnosť počíta raz. Požadované zručnosti a zručnosti výhodou sa môžu prekrývať. Kliknutím na zručnosť zobrazíte zdrojové ponuky.',
    analystRankTypes: '{known} unikátnych zručností má známy typ; {unknown} nemá typ alebo má nejednotný typ. Tie sa do rebríčkov kategórií nezahŕňajú.',
    analystRankEmpty: 'V tejto kategórii nie sú zahrnuté zručnosti.', analystRankQuality: '{excluded} ponúk z kontextu bolo vylúčených kontrolou kvality. Zahrnutie neznamená ľudské overenie.'
  },
  uk: {
    analystRankTitle: 'Топ {n} — {category}', analystRankAll: 'Усі навички', analystRankTech: 'Технології',
    analystRankLanguage: 'Природні мови', analystRankSoft: 'М’які навички', analystRankSkill: 'Навичка',
    analystRankStatus: '{n} навичок у рейтингу', analystRankSample: '{n} включених вакансій; показано {shown} із {available} унікальних навичок категорії.',
    analystRankLeading: '{skill} очолює показаний рейтинг: {n} вакансій ({share} вибірки).',
    analystRankOverlap: 'Кожна вакансія зараховується для навички один раз. Обов’язкові й бажані навички можуть перетинатись. Натисніть на навичку, щоб побачити джерела.',
    analystRankTypes: '{known} унікальних навичок мають відомий тип; {unknown} не мають типу або мають суперечливий тип. У рейтингах категорій останні не враховуються.',
    analystRankEmpty: 'У цій категорії немає включених навичок.', analystRankQuality: '{excluded} вакансій із контексту відсіяно за правилами якості. Включення не означає людську перевірку.'
  },
  cs: {
    analystRankTitle: 'Top {n} — {category}', analystRankAll: 'Všechny dovednosti', analystRankTech: 'Technologie',
    analystRankLanguage: 'Přirozené jazyky', analystRankSoft: 'Měkké dovednosti', analystRankSkill: 'Dovednost',
    analystRankStatus: '{n} dovedností v žebříčku', analystRankSample: '{n} zahrnutých nabídek; zobrazeno {shown} z {available} unikátních dovedností v kategorii.',
    analystRankLeading: '{skill} vede v zobrazeném žebříčku: {n} nabídek ({share} vzorku).',
    analystRankOverlap: 'Každá nabídka se pro dovednost počítá jednou. Požadované dovednosti a dovednosti výhodou se mohou překrývat. Kliknutím zobrazíte zdrojové nabídky.',
    analystRankTypes: '{known} unikátních dovedností má známý typ; {unknown} nemá typ nebo má nejednotný typ. Tyto dovednosti se v žebříčcích kategorií nezahrnují.',
    analystRankEmpty: 'V této kategorii nejsou zahrnuté dovednosti.', analystRankQuality: '{excluded} nabídek bylo vyloučeno kontrolou kvality. Zahrnutí neznamená lidské ověření.'
  },
  de: {
    analystRankTitle: 'Top {n} — {category}', analystRankAll: 'Alle Kompetenzen', analystRankTech: 'Technologien',
    analystRankLanguage: 'Natürliche Sprachen', analystRankSoft: 'Soziale Kompetenzen', analystRankSkill: 'Kompetenz',
    analystRankStatus: '{n} Kompetenzen in der Rangliste', analystRankSample: '{n} berücksichtigte Stellen; {shown} von {available} unterschiedlichen Kompetenzen dieser Kategorie werden angezeigt.',
    analystRankLeading: '{skill} führt die dargestellte Rangliste an: {n} Stellen ({share} der Stichprobe).',
    analystRankOverlap: 'Pro Kompetenz zählt jede Stelle einmal. Erforderliche und wünschenswerte Nennungen können sich überschneiden. Wählen Sie eine Kompetenz aus, um die Quellstellen zu sehen.',
    analystRankTypes: '{known} unterschiedliche Kompetenzen haben einen bekannten Typ; {unknown} haben keinen oder widersprüchliche Typen. Letztere fehlen in Kategorie-Ranglisten.',
    analystRankEmpty: 'Keine berücksichtigten Kompetenzen in dieser Kategorie.', analystRankQuality: '{excluded} Stellen wurden durch Qualitätsregeln ausgeschlossen. Berücksichtigung bedeutet keine menschliche Prüfung.'
  }
};
for (const [lang, messages] of Object.entries(analystRankingMessages)) Object.assign(MESSAGES[lang], messages);

const analystSalaryMessages = {
  en: {
    analystSalaryTitle: 'Salary analysis', analystSalaryMean: 'Mean advertised minimum',
    analystSalaryBasis: 'Comparable advertised lower bounds in EUR/month: {n} of {total} eligible postings. These are advertised minima, not actual earnings.',
    analystSalaryConverted: '{n} observations converted from another currency or period using dashboard assumptions and rates.',
    analystSmallSalary: 'Small salary sample (fewer than 5 observations); interpret the figures cautiously.'
  },
  sk: {
    analystSalaryTitle: 'Mzdová analýza', analystSalaryMean: 'Priemer ponúkaných miním',
    analystSalaryBasis: 'Porovnateľné ponúkané minimá v EUR/mesiac: {n} z {total} zahrnutých ponúk. Ide o ponúkané minimá, nie skutočné zárobky.',
    analystSalaryConverted: '{n} hodnôt prepočítaných z inej meny alebo obdobia podľa pravidiel a kurzov dashboardu.',
    analystSmallSalary: 'Malá mzdová vzorka (menej ako 5 hodnôt); údaje interpretujte opatrne.'
  },
  uk: {
    analystSalaryTitle: 'Аналіз зарплат', analystSalaryMean: 'Середнє запропонованих мінімумів',
    analystSalaryBasis: 'Порівнювані оголошені мінімуми в EUR/місяць: {n} із {total} включених вакансій. Це запропоновані мінімуми, а не фактичні заробітки.',
    analystSalaryConverted: '{n} значень перераховано з іншої валюти або періоду за правилами й курсами dashboard.',
    analystSmallSalary: 'Мала зарплатна вибірка (менше 5 значень); інтерпретуйте показники обережно.'
  },
  cs: {
    analystSalaryTitle: 'Mzdová analýza', analystSalaryMean: 'Průměr nabízených minim',
    analystSalaryBasis: 'Srovnatelná nabízená minima v EUR/měsíc: {n} z {total} zahrnutých nabídek. Jde o nabízená minima, nikoli skutečné výdělky.',
    analystSalaryConverted: '{n} hodnot přepočteno z jiné měny nebo období podle pravidel a kurzů dashboardu.',
    analystSmallSalary: 'Malý mzdový vzorek (méně než 5 hodnot); údaje interpretujte opatrně.'
  },
  de: {
    analystSalaryTitle: 'Gehaltsanalyse', analystSalaryMean: 'Durchschnitt der angebotenen Mindestgehälter',
    analystSalaryBasis: 'Vergleichbare angebotene Mindestgehälter in EUR/Monat: {n} von {total} berücksichtigten Stellen. Es sind keine tatsächlichen Einkommen.',
    analystSalaryConverted: '{n} Werte aus anderer Währung oder anderem Zeitraum nach Dashboard-Regeln und Kursen umgerechnet.',
    analystSmallSalary: 'Kleine Gehaltsstichprobe (weniger als 5 Werte); Ergebnisse vorsichtig interpretieren.'
  }
};
for (const [lang, messages] of Object.entries(analystSalaryMessages)) Object.assign(MESSAGES[lang], messages);

const analystComparisonMessages = {
  en: {
    analystComparisonTitle: 'Skill comparison — {a} vs {b}', analystEligible: 'Eligible postings',
    analystOverlap: 'Overlap', analystOnly: 'Only {skill}', analystBothSkills: 'Both skills', analystNeither: 'Neither skill',
    analystComparisonNote: 'Both shares use the same eligible sample. One posting can mention both skills. Salary values are comparable advertised minima, not causal effects.',
    analystComparisonLeading: '{skill} appears in {n} more postings ({pp} percentage points difference).',
    analystComparisonTie: 'Both skills appear in the same number of postings in this sample.'
  },
  sk: {
    analystComparisonTitle: 'Porovnanie zručností — {a} vs {b}', analystEligible: 'Zahrnuté ponuky',
    analystOverlap: 'Prekryv', analystOnly: 'Len {skill}', analystBothSkills: 'Obe zručnosti', analystNeither: 'Ani jedna zručnosť',
    analystComparisonNote: 'Oba podiely vychádzajú z rovnakej vzorky. Ponuka môže uvádzať obe zručnosti. Mzdy sú porovnateľné ponúkané minimá, nie príčinné účinky.',
    analystComparisonLeading: '{skill} sa uvádza v o {n} ponukách viac (rozdiel {pp} percentuálnych bodov).',
    analystComparisonTie: 'Obe zručnosti sa v tejto vzorke uvádzajú v rovnakom počte ponúk.'
  },
  uk: {
    analystComparisonTitle: 'Порівняння навичок — {a} та {b}', analystEligible: 'Включені вакансії',
    analystOverlap: 'Перетин', analystOnly: 'Лише {skill}', analystBothSkills: 'Обидві навички', analystNeither: 'Жодна з навичок',
    analystComparisonNote: 'Обидві частки розраховано від однієї вибірки. Вакансія може містити обидві навички. Зарплати — порівнювані оголошені мінімуми, а не причинні ефекти.',
    analystComparisonLeading: '{skill} згадується на {n} вакансій частіше (різниця {pp} відсоткових пунктів).',
    analystComparisonTie: 'Обидві навички зустрічаються в однаковій кількості вакансій цієї вибірки.'
  },
  cs: {
    analystComparisonTitle: 'Porovnání dovedností — {a} vs {b}', analystEligible: 'Zahrnuté nabídky',
    analystOverlap: 'Překryv', analystOnly: 'Jen {skill}', analystBothSkills: 'Obě dovednosti', analystNeither: 'Ani jedna dovednost',
    analystComparisonNote: 'Oba podíly vycházejí ze stejného vzorku. Nabídka může uvádět obě dovednosti. Mzdy jsou srovnatelná nabízená minima, nikoli příčinné účinky.',
    analystComparisonLeading: '{skill} je uvedena v o {n} nabídkách více (rozdíl {pp} procentních bodů).',
    analystComparisonTie: 'Obě dovednosti jsou v této vzorku uvedeny ve stejném počtu nabídek.'
  },
  de: {
    analystComparisonTitle: 'Kompetenzvergleich — {a} vs {b}', analystEligible: 'Berücksichtigte Stellen',
    analystOverlap: 'Überschneidung', analystOnly: 'Nur {skill}', analystBothSkills: 'Beide Kompetenzen', analystNeither: 'Keine der Kompetenzen',
    analystComparisonNote: 'Beide Anteile verwenden dieselbe Stichprobe. Eine Stelle kann beide Kompetenzen nennen. Gehälter sind vergleichbare angebotene Mindestwerte, keine kausalen Effekte.',
    analystComparisonLeading: '{skill} erscheint in {n} Stellen mehr ({pp} Prozentpunkte Unterschied).',
    analystComparisonTie: 'Beide Kompetenzen erscheinen in gleich vielen Stellen dieser Stichprobe.'
  }
};
for (const [lang, messages] of Object.entries(analystComparisonMessages)) Object.assign(MESSAGES[lang], messages);

const analystRelationshipMessages = {
  en: {
    analystRelationshipsTitle: 'Skill relationships — {skills}', analystAnchorCount: 'Postings with all anchor skills',
    analystRelationshipAvailable: 'Additional skills in category', analystConditionalShare: 'Share among anchor postings (confidence)',
    analystBaselineShare: 'Share in entire sample', analystSupport: 'Joint share (support)', analystLift: 'Lift',
    analystRelationshipLeading: '{skill} occurs in {n} of {total} anchor postings ({share}).',
    analystRelationshipNote: 'Confidence is the observed share among postings with all anchor skills. Support uses the entire contextual sample. Lift divides confidence by baseline share (1 = same frequency as baseline). This is co-occurrence, not causation or a prediction.',
    analystNoAnchors: 'No eligible postings contain all these anchor skills.',
    analystSmallAnchors: 'Small anchor sample (fewer than 5 postings); relationships may be unstable.',
    analystRelationshipTypes: '{n} additional skills have unknown or conflicting types; they are omitted from category-specific results.',
    analystRelationshipQuality: '{n} excluded postings contain all anchor skills.'
  },
  sk: {
    analystRelationshipsTitle: 'Súvislosti zručností — {skills}', analystAnchorCount: 'Ponuky so všetkými zadanými zručnosťami',
    analystRelationshipAvailable: 'Ďalšie zručnosti v kategórii', analystConditionalShare: 'Podiel medzi zadanými ponukami (confidence)',
    analystBaselineShare: 'Podiel v celej vzorke', analystSupport: 'Spoločný podiel (support)', analystLift: 'Lift',
    analystRelationshipLeading: '{skill} sa vyskytuje v {n} z {total} ponúk so zadanými zručnosťami ({share}).',
    analystRelationshipNote: 'Confidence je pozorovaný podiel medzi ponukami so všetkými zadanými zručnosťami. Support používa celú kontextovú vzorku. Lift delí confidence základným podielom (1 = rovnaká frekvencia). Ide o spoločný výskyt, nie príčinu ani predpoveď.',
    analystNoAnchors: 'Žiadna zahrnutá ponuka neobsahuje všetky zadané zručnosti.',
    analystSmallAnchors: 'Malá vzorka (menej ako 5 ponúk); súvislosti môžu byť nestabilné.',
    analystRelationshipTypes: '{n} ďalších zručností má neznámy alebo nejednotný typ; nezahŕňajú sa do výsledkov konkrétnej kategórie.',
    analystRelationshipQuality: '{n} vylúčených ponúk obsahuje všetky zadané zručnosti.'
  },
  uk: {
    analystRelationshipsTitle: 'Зв’язки навичок — {skills}', analystAnchorCount: 'Вакансії з усіма заданими навичками',
    analystRelationshipAvailable: 'Додаткові навички в категорії', analystConditionalShare: 'Частка серед вакансій з основними навичками (confidence)',
    analystBaselineShare: 'Частка в усій вибірці', analystSupport: 'Спільна частка (support)', analystLift: 'Lift',
    analystRelationshipLeading: '{skill} зустрічається в {n} із {total} вакансій з усіма заданими навичками ({share}).',
    analystRelationshipNote: 'Confidence — спостережувана частка серед вакансій з усіма заданими навичками. Support розраховується від усієї вибірки. Lift ділить confidence на базову частку (1 = така сама частота). Це спільна зустрічальність, а не причинність чи прогноз.',
    analystNoAnchors: 'Немає включених вакансій, що містять усі задані навички.',
    analystSmallAnchors: 'Мала вибірка (менше 5 вакансій); зв’язки можуть бути нестійкими.',
    analystRelationshipTypes: '{n} додаткових навичок мають невідомий чи суперечливий тип; їх виключено з результатів конкретної категорії.',
    analystRelationshipQuality: '{n} відсіяних вакансій містять усі задані навички.'
  },
  cs: {
    analystRelationshipsTitle: 'Souvislosti dovedností — {skills}', analystAnchorCount: 'Nabídky se všemi zadanými dovednostmi',
    analystRelationshipAvailable: 'Další dovednosti v kategorii', analystConditionalShare: 'Podíl mezi zadanými nabídkami (confidence)',
    analystBaselineShare: 'Podíl v celém vzorku', analystSupport: 'Společný podíl (support)', analystLift: 'Lift',
    analystRelationshipLeading: '{skill} se vyskytuje v {n} z {total} nabídek se zadanými dovednostmi ({share}).',
    analystRelationshipNote: 'Confidence je pozorovaný podíl mezi nabídkami se všemi zadanými dovednostmi. Support používá celý vzorek. Lift dělí confidence základním podílem (1 = stejná četnost). Jde o společný výskyt, nikoli příčinu či předpověď.',
    analystNoAnchors: 'Žádná zahrnutá nabídka neobsahuje všechny zadané dovednosti.',
    analystSmallAnchors: 'Malý vzorek (méně než 5 nabídek); souvislosti mohou být nestabilní.',
    analystRelationshipTypes: '{n} dalších dovedností má neznámý nebo nejednotný typ; nejsou zahrnuty do výsledků podle kategorie.',
    analystRelationshipQuality: '{n} vyřazených nabídek obsahuje všechny zadané dovednosti.'
  },
  de: {
    analystRelationshipsTitle: 'Kompetenzzusammenhänge — {skills}', analystAnchorCount: 'Stellen mit allen Ausgangskompetenzen',
    analystRelationshipAvailable: 'Weitere Kompetenzen in der Kategorie', analystConditionalShare: 'Anteil unter Ausgangsstellen (Confidence)',
    analystBaselineShare: 'Anteil in der Gesamtstichprobe', analystSupport: 'Gemeinsamer Anteil (Support)', analystLift: 'Lift',
    analystRelationshipLeading: '{skill} tritt in {n} von {total} Stellen mit den Ausgangskompetenzen auf ({share}).',
    analystRelationshipNote: 'Confidence ist der beobachtete Anteil unter Stellen mit allen Ausgangskompetenzen. Support verwendet die gesamte Stichprobe. Lift teilt Confidence durch den Basisanteil (1 = gleiche Häufigkeit). Dies ist gemeinsames Auftreten, keine Ursache oder Vorhersage.',
    analystNoAnchors: 'Keine berücksichtigte Stelle enthält alle Ausgangskompetenzen.',
    analystSmallAnchors: 'Kleine Stichprobe (weniger als 5 Stellen); Zusammenhänge können instabil sein.',
    analystRelationshipTypes: '{n} weitere Kompetenzen haben unbekannte oder widersprüchliche Typen; sie fehlen in kategoriespezifischen Ergebnissen.',
    analystRelationshipQuality: '{n} ausgeschlossene Stellen enthalten alle Ausgangskompetenzen.'
  }
};
for (const [lang, messages] of Object.entries(analystRelationshipMessages)) Object.assign(MESSAGES[lang], messages);

const analystProfileMessages = {
  en: {
    analystProfileTitle: 'Profile comparison — {a} vs {b}', analystBothRoles: 'Both roles', analystNeitherRole: 'Neither role',
    analystProfileTie: 'Both role categories have the same number of postings in this sample.',
    analystProfileNote: 'Both roles use the same eligible sample. A multi-role posting can belong to both groups. Salary values are comparable advertised minima, not causal effects.',
    analystRemoteCount: 'Remote / hybrid: {n} of {total} postings.'
  },
  sk: {
    analystProfileTitle: 'Porovnanie profilov — {a} vs {b}', analystBothRoles: 'Obe roly', analystNeitherRole: 'Ani jedna rola',
    analystProfileTie: 'Obe kategórie rolí majú v tejto vzorke rovnaký počet ponúk.',
    analystProfileNote: 'Obe roly vychádzajú z rovnakej vzorky. Ponuka s viacerými rolami môže patriť do oboch skupín. Mzdy sú porovnateľné ponúkané minimá, nie príčinné účinky.',
    analystRemoteCount: 'Na diaľku / hybridne: {n} z {total} ponúk.'
  },
  uk: {
    analystProfileTitle: 'Порівняння профілів — {a} та {b}', analystBothRoles: 'Обидві ролі', analystNeitherRole: 'Жодна з ролей',
    analystProfileTie: 'Обидві категорії ролей мають однакову кількість вакансій у цій вибірці.',
    analystProfileNote: 'Обидві ролі використовують однакову вибірку. Вакансія з кількома ролями може належати до обох груп. Зарплати — порівнювані оголошені мінімуми, а не причинні ефекти.',
    analystRemoteCount: 'Віддалено / гібридно: {n} із {total} вакансій.'
  },
  cs: {
    analystProfileTitle: 'Porovnání profilů — {a} vs {b}', analystBothRoles: 'Obě role', analystNeitherRole: 'Ani jedna role',
    analystProfileTie: 'Obě kategorie rolí mají v tomto vzorku stejný počet nabídek.',
    analystProfileNote: 'Obě role vycházejí ze stejného vzorku. Nabídka s více rolemi může patřit do obou skupin. Mzdy jsou srovnatelná nabízená minima, nikoli příčinné účinky.',
    analystRemoteCount: 'Na dálku / hybridně: {n} z {total} nabídek.'
  },
  de: {
    analystProfileTitle: 'Profilvergleich — {a} vs {b}', analystBothRoles: 'Beide Rollen', analystNeitherRole: 'Keine der Rollen',
    analystProfileTie: 'Beide Rollen haben gleich viele Stellen in dieser Stichprobe.',
    analystProfileNote: 'Beide Rollen verwenden dieselbe Stichprobe. Eine Stelle mit mehreren Rollen kann beiden Gruppen angehören. Gehälter sind vergleichbare angebotene Mindestwerte, keine kausalen Effekte.',
    analystRemoteCount: 'Remote / hybrid: {n} von {total} Stellen.'
  }
};
for (const [lang, messages] of Object.entries(analystProfileMessages)) Object.assign(MESSAGES[lang], messages);

const analystContextMessages = {
  en: {
    analystNewConversation: 'New conversation', analystInheritedContext: 'Using the previous query’s context.',
    analystContextRequired: 'Ask a complete question first, then refine it with a follow-up.',
    analyticsChatUnsupported: 'Unsupported or ambiguous question. Try a complete analytical query or a refinement such as “A iba v Bratislave?”.'
  },
  sk: {
    analystNewConversation: 'Nová konverzácia', analystInheritedContext: 'Používa sa kontext predchádzajúcej otázky.',
    analystContextRequired: 'Najprv položte úplnú otázku a potom ju spresnite.',
    analyticsChatUnsupported: 'Nepodporovaná alebo nejednoznačná otázka. Skúste úplnú analytickú otázku alebo spresnenie, napríklad „A iba v Bratislave?“.'
  },
  uk: {
    analystNewConversation: 'Нова розмова', analystInheritedContext: 'Використано контекст попереднього запиту.',
    analystContextRequired: 'Спочатку поставте повне запитання, а потім уточніть його.',
    analyticsChatUnsupported: 'Непідтримуване або неоднозначне запитання. Спробуйте повний аналітичний запит або уточнення, наприклад «A iba v Bratislave?».'
  },
  cs: {
    analystNewConversation: 'Nová konverzace', analystInheritedContext: 'Používá se kontext předchozí otázky.',
    analystContextRequired: 'Nejprve položte úplnou otázku a potom ji upřesněte.',
    analyticsChatUnsupported: 'Nepodporovaná nebo nejednoznačná otázka. Zkuste úplnou analytickou otázku nebo upřesnění, například „A iba v Bratislave?“.'
  },
  de: {
    analystNewConversation: 'Neue Unterhaltung', analystInheritedContext: 'Der Kontext der vorherigen Frage wird verwendet.',
    analystContextRequired: 'Stellen Sie zuerst eine vollständige Frage und präzisieren Sie sie anschließend.',
    analyticsChatUnsupported: 'Nicht unterstützte oder mehrdeutige Frage. Versuchen Sie eine vollständige Analysefrage oder eine Präzisierung wie „A iba v Bratislave?“.'
  }
};
for (const [lang, messages] of Object.entries(analystContextMessages)) Object.assign(MESSAGES[lang], messages);
