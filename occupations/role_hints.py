"""Bilingual occupation signals. A title alone cannot activate a duty rule."""
import re
from dataclasses import dataclass
from unicodedata import normalize


def fold(text):
    # One output character per input character keeps offsets into the original
    # Slovak text, including when a title contains punctuation or emoji.
    return "".join(normalize("NFD", c.lower())[0] for c in (text or ""))


@dataclass(frozen=True)
class Rule:
    code: str
    title: re.Pattern
    duty: re.Pattern
    specific: bool
    context: re.Pattern | None


def rule(code, title, duty, *, specific=False, context=None):
    """Match complete terms, with a bounded gap for related words."""
    def pattern(expr):
        return re.compile(r"(?<!\w)(?:" + expr + r")(?!\w)")
    return Rule(code, pattern(title), pattern(duty), specific, pattern(context) if context else None)


# The more specific tier requires evidence that distinguishes a specialism
# from a broader role (e.g. data quality versus general reporting).
DEVELOPER = r"developer\w*|vyvojar\w*|programator\w*|softverov\w* inzinier\w*|(?:software|sw|python|java|go|backend) engineer"
ADMIN = r"admin\w*|spravca|it (?:specialista|specialist|support)|system\w* (?:engineer|inzinier)"
IT_SUPPORT = r"support|podpor\w*|help ?desk|service (?:desk|descu)|it sluzieb|key user"
ANALYTICS = r"analy(?:st|tik|ticka|za|tics)|data (?:analyst|specialist|reporting)|reporting|bi"
DATA_TOPIC = r"datov\w*(?!\s+(?:inzinier|vedec|architekt)\w*)"
TEST = r"test(?:s|er\w*|ing|ov\w*)?|qa|quality (?:assurance|engineer)|sdet"
MANAGER = r"manager|manazer\w*|lead|director|head|veduc\w*"

# Broad business titles require a separate technology signal. Context can
# establish a domain but cannot by itself nominate an occupation.
ICT = (r"it|ict|erp|sap|crm|cloud|edge computing|ai|identity security|iam|software|softver\w*|digital\w*|"
       r"platform\w*|infrastructure|cyber\w*|informacn\w* system\w*|"
       r"information systems?|applications?|aplikaci\w*|systems? architecture|"
       r"technology|technologies|data systems?|network\w*|databa\w*|apis?|web\w*|devops|sql|automation|"
       r"servicenow|help ?desk|service (?:desk|descu)|technical (?:issues?|support)|l1 support")
SYSTEMS = (r"it|ict|server\w*|windows|linux|active directory|sccm|intune|sharepoint|"
           r"zabbix|ansible|microsoft 365|workday|sys\s*admin\w*|system\w* admin\w*|"
           r"application support|aplikacn\w* podpor\w*|hr systems?|cloud|infrastruktur\w*")

RULES = (
    # Software development and integration
    rule("2512.4", DEVELOPER,
         r"microservices?|distributed systems?|backend\w*|software development|develop\w* .{0,30}?platform|"
         r"(?:develop(?:s|ing|ed)?|implement(?:ing|s|ed)?|maintain\w*)\b.{0,65}?(?:applications?|services?|"
         r"software|features?|engines?|platform)|full[- ]?stack development|vyvoj aplikacii|spring boot|"
         r"vyvoj\w* .{0,35}?(?:softver\w*|sluz\w*)"),
    rule("2514.2", r"low[- ]code|crm .{0,20}?developer",
         r"enterprise application development|custom applications?|develop\w* web resources", specific=True),
    rule("2514.2", r"application developer|application engineer|low[- ]code|abap|sap developer|"
         r"servicenow developer|dynamics .{0,25}developer|sw developer|workflow engineer",
         r"applications?|aplikaci\w*|abap|sap solutions?|customizations?|workflows?|low[- ]code|servicenow solutions?"),
    rule("2514.2", r"automation (?:developer|engineer)|(?:digital|automation) analyst|developer",
         r"automated .{0,24}?solutions?|automation solutions?|workflow automation\w*|desktop applications?|"
         r"desktopove aplikaci\w*", context=ICT),
    rule("2514.2.1", r"embedded|firmware|vstavane\w*",
         r"embedded (?:systems?|software)|firmware|microcontrollers?|mikrokontroler\w*|vstavan\w* system\w*", specific=True),
    rule("2514.2.2", r"ios|android|mobile (?:app\w* )?(?:developer|engineer)|mobiln\w* aplikaci\w*",
         r"(?:ios|android|mobile) (?:applications?|apps?)|software for (?:ios|android)|mobiln\w* aplikaci\w*|"
         r"swiftui|kotlin", specific=True, context=DEVELOPER + r"|engineer|inzinier\w*|programming|build|develop\w*"),
    rule("2514.4", r"plc|automatizaci\w*|process control",
         r"plc|programmable logic controller\w*|programovanie automatov", specific=True),
    rule("2513.5", r"front[- ]?end|full[- ]?stack|web\w* (?:developer|aplikaci\w*)|php|magento|vyvojar\w* web\w*",
         r"angular|react|vue\w*|web (?:pages?|applications?|development)|html|css|e[- ]?commerce|php|"
         r"front[- ]?end|intranet|webov\w* (?:stran\w*|aplikaci\w*)"),
    rule("2512.5", r"react|front[- ]?end|ui developer|user interface",
         r"(?:ui|interface|react) components?|komponent\w* rozhrania", specific=True),
    rule("2519.7.1", r"game\w* tester|tester hier", r"games?|gameplay|herne\w*", specific=True),
    rule("2513.3", r"(?:ui|ux|interface) designer|dizajner\w* rozhrani\w*",
         r"user interfaces?|interface design|visual design|vizualn\w* dizajn", specific=True),
    rule("2513.1", r"(?:game|games) (?:developer|engineer|programmer)|vyvojar\w* hier|herny vyvojar",
         r"games?|gameplay|gaming|vyvoj hier", specific=True),
    rule("2513.4", r"(?:digital|web) (?:platforms?|content)|obsahu|webmaster",
         r"web content|digital content|content creation|sprava obsahu|tvorba obsahu"),
    rule("2512.8", DEVELOPER, r"cloud[- ](?:native|based) .{0,35}?(?:saas|microservices?)|serverless applications?", specific=True),
    rule("2511.17", r"integration|integraci\w*|system\w* inzinier|system\w* engineer|technical specialist",
         r"(?:develop\w*|design\w*|implement\w*|build\w*|manag\w*) .{0,45}?integrations?|integration of|integraci\w* system\w*"),
    rule("2511.16", r"integration consultant|integracn\w* konzultant\w*",
         r"integrations?|integration scenarios?|integraci\w*", specific=True),

    # Data engineering, reporting and AI
    rule("2511.4", r"data scientist|datov\w* vedec", r"(?:train|build|predictive|statistical) models?|machine learning|prediktivn\w* model\w*"),
    rule("2511.3", DATA_TOPIC, r"dashboards?|power ?bi|vizualizaci\w*|analyz\w* (?:dat|udajov)"),
    rule("2511.3", ANALYTICS,
         r"dashboards?|power ?bi|data (?:analysis|analytics|collection|processing)|analy[sz]\w* .{0,32}?data|"
         r"reports? for .{0,32}?(?:management|stakeholders)|reporting solutions?|data streams?|analyz\w* (?:dat|udajov)|reportov\w*|vizualizaci\w*"),
    rule("2519.1", r"data (?:analyst|quality|specialist)|master data|kvalit\w* (?:dat|udajov)",
         r"data quality (?:issues?|remediation|rules?|controls?)|master data management|data integrity checks?|"
         r"kvalit\w* (?:dat|udajov)", specific=True),
    rule("2511.20", r"(?:data|analytics|datov\w*) ?(?:& ai )?(?:engineer\w*|inzinier\w*)|etl|lakehouse",
         r"pipelines?|etl|elt|data (?:lake\w*|platform\w*|models?|warehouse|integration)|transform data|"
         r"databricks|analytics solutions?|datov\w* (?:tok\w*|model\w*|sklad\w*)"),
    rule("2521.3", r"(?:sql|database|databaz\w*) (?:developer|vyvojar\w*)",
         r"t-sql|pl/sql|stored procedures?|databazov\w* procedur\w*", specific=True),
    rule("2511.11", r"gen ?ai|generative ai|ai(?:ops)? (?:systems? )?(?:engineer|specialist|"
         r"developer|expert|scientist|automation|intern)|ml engineer|machine learning|"
         r"umelej inteligencie|ai (?:&|and) (?:analytics|automation)",
         r"data science experiments?|implementation of ai|ai (?:agents?|models?|solutions?|initiatives?|systems?|"
         r"methodologies)|multi[- ]agent|llms?|rag|neural networks?|pytorch|machine learning|ai[- ]based|"
         r"umela inteligencia|strojov\w* ucen\w*"),
    rule("2511.2", r"ai|ml|vision|videni\w*", r"computer vision|image segmentation|pocitacov\w* videni\w*", specific=True),

    # Platform operations, user support and networks
    rule("2512.7", r"devops|platform engineer|(?<!test )automation engineer|infrastructure engineer",
         r"ci[/ -]cd|infrastructure as code|infrastructure-as-code|continuous integration|terraform|gitops|devops|"
         r"deployment pipelines?|automatizaci\w* nasadenia"),
    rule("2512.1", r"cloud (?:engineer|specialist)|it engineer|cloud infrastructure|cloudov\w* inzinier",
         r"cloud (?:infrastructure|solutions?|platforms?)|kubernetes|azure cloud|cloud and on[- ]premise|"
         r"cloudov\w* infrastruktur\w*"),
    rule("2522.1", ADMIN + r"|linux engineer|sccm|intune|infrastructure specialist|infrastruktury|ansible|workplace engineer",
         r"servers?|windows|linux|active directory|infrastructure|microsoft 365|sccm|intune|sharepoint|"
         r"monitoring systems?|automation platform|systemov|serverov|sprav\w* siete", context=SYSTEMS),
    rule("2522.1", r"operations|support engineer", r"(?:2nd level|production) incidents?|system stability|second[- ]line support", context=SYSTEMS),
    rule("2522.1.1", r"network (?:engineer|admin\w*)|sietov\w* (?:inzinier\w*|administrator\w*)",
         r"(?:manag\w*|configur\w*|maintain\w*) .{0,35}?network infrastructure|sprav\w* siet\w*"),
    rule("2523.3", r"sd[- ]?wan|network engineer|sietov\w* inzinier",
         r"network design|security solutions?|network planning|navrh siet\w*"),
    rule("3512.1", IT_SUPPORT,
         r"user requests?|service desk|ticketing|l1 support|first[- ]line|support tickets?|"
         r"resolving technical issues|user support|it support for colleagues|podpor\w* pouzivatel\w*|"
         r"riesen\w* poziadav\w*", context=ICT),
    rule("3512.4", IT_SUPPORT + r"|servisny technik|it technik",
         r"end devices?|devices,? and it tools|hardware/software|workstations?|installation of (?:software|"
         r"hardware)|installing .{0,25}?devices|payment terminals?|pocitac\w*|instalaci\w* zariadeni"),
    rule("3521.1", r"audiovizual\w*|audio[- ]?visual|av technician",
         r"video conferencing|av systems?|audiovisual technology|videokonferenci\w*|projekci\w*"),

    # Quality assurance and information security
    rule("2519.7", TEST,
         r"manual tests?|test (?:plans?|cases?|scenarios?|automation|scripts?)|automated tests?|"
         r"automate .{0,32}?tests?|software (?:quality|bugs?)|testing (?:web|our|strategies)|software defects?|"
         r"testovaci\w* (?:scenar\w*|pripad\w*)|testovani\w* (?:softver\w*|aplikaci\w*)"),
    rule("2519.6", TEST, r"(?:business )?requirements into .{0,35}?test cases?|design test cases|navrh testovacich scenarov", specific=True),
    rule("2519.7.4", TEST, r"hardware and software|software with hardware|system[- ]level testing", specific=True),
    rule("2529.7", r"soc|mdr|cyber ?security analyst|defen[cs]e analyst|incident responder",
         r"security (?:alerts?|incidents?)|cyber threats?|incident response|threat hunting|bezpecnostn\w* incident\w*"),
    rule("2529.4", r"security|bezpecnost\w*|penetration tester",
         r"ethical hack(?:er|ing)|penetration testing|penetracn\w* test\w*", specific=True),
    rule("2529.6", r"security (?:technik|administrator|engineer)|fw .{0,25}?engineer|firewall|cybersecurity|soc|fortinet|technical specialist",
         r"firewalls?|security (?:measures|management systems?|controls?)|socaas|fortigate|bezpecnostn\w* opatren\w*"),
    rule("2529.8", MANAGER, r"(?:security|cyber) risks?|kybernetick\w* rizik\w*", context=ICT),
    rule("2511.18", r"auditor\w*", r"(?:cyber|information|it) security|informacn\w* bezpecnost\w*"),

    # Configuration, consulting and analysis
    rule("2511.10", r"consultant|konzultant\w*|nasadzovania ai",
         r"implementation|configur\w*|business processes|process (?:improvements?|optimization)|consultations?|"
         r"consulting|customer needs|customer projects|implementaci\w*|konfiguraci\w*|podnikov\w* proces\w*", context=ICT),
    rule("2514.1", r"crm|model builder|aplika\w* (?:inzinier|administrator)|workday|"
         r"business analyst|communication management|wms|informacn\w* system\w*|support expert",
         r"configur\w*|customizations?|parameterization|workday hcm|warehouse management systems?|(?:planning|"
         r"simulation)\b.{0,45}?models?|nastaven\w* aplikaci\w*"),
    rule("2511.9", r"business analy\w*|biznis analy\w*|process owner|transformacie procesov",
         r"(?:gather|gathering|capture) requirements|(?:technology|business|functional) requirements?|"
         r"business processes|business challenges|digitalization|system changes|biznis poziadav\w*|"
         r"analyz\w* procesov", context=ICT),
    rule("2511.13", r"it analy\w*|system\w* analy\w*|operations support analyst",
         r"api design|technical documentation|system requirements?|business requirements?|technick\w* specifikaci\w*"),
    rule("2519.3", r"release manager|change manager|applications? .{0,5}support",
         r"release management|patch deployment|change implementations?|riaden\w* zmien"),

    # Architecture and management
    rule("2511.14", r"architect|architekt\w*",
         r"solution design|architectures?|system design|design\w*\b.{0,65}?(?:solutions?|components?)|"
         r"navrh\w* .{0,25}?riesen\w*", context=ICT),
    rule("2512.6", r"architect|architekt\w*",
         r"cloud architectures?|architectures? (?:in|on) (?:aws|azure)|cloudov\w* architektur\w*", specific=True),
    rule("2512.3", r"software (?:architect|engineer)|architect",
         r"(?:own|drive|define) .{0,25}?architecture|architecture analysis|software architecture", specific=True, context=ICT),
    rule("1330.5.1", r"engineering manager|team lead(?:er)?|veduc\w* timu",
         r"(?:development|software engineering) team|team of (?:software )?engineers|tim\w* vyvojar\w*", specific=True, context=ICT),
    rule("1330.5", r"(?:head|director|manager)", r"itsm|application portfolio|it service (?:&|and) support|it operations|prevadzk\w* it"),
    rule("1330.2", r"(?:global |group )?it director|cio|riaditel\w* it",
         r"(?:operating|capital|it) budgets?|enterprise applications|it strategy|it strategi\w*", specific=True),
    rule("1330.6", r"product (?:manager|owner)|service owner|portfolio manager|produktov\w* manazer\w*",
         r"backlog|roadmap|prioritiz\w*|user stories|portfolio strategy|produktov\w* strategi\w*", context=ICT),
    rule("1330.7", r"(?:project|program) manager|projektov\w*(?:/a)? manazer\w*|delivery lead|release train engineer",
         r"it project\w*|software changes|cloud service\w*|sap|scrum|software delivery|it projekt\w*|projekt\w* v oblasti it"),
    rule("1330.1.1.1", r"transforma\w* (?:manager|lead|director)|lider\w* transforma\w*|digitalization manager",
         r"organizational change|ai strategy|digital transformation|digitaln\w* transformaci\w*"),
)


NEGATED = re.compile(r"\b(?:no|without|not|does not involve|bez|nevyzaduje sa)\s+(?:any\s+)?$")


def role_hints(job):
    """Return original matching fragments so a reviewer can check every rule."""
    title = job.get("title") or ""
    summary = job.get("summary") or ""
    folded_title, folded_summary = fold(title), fold(summary)
    hints = {}
    # Known technologies and domains can confirm the context of a broad
    # title. Only the team's dictionary supplies links to ESCO skills.
    domains = [s["canonical"] for s in job.get("skills", [])
               if s.get("type") in {"technology", "domain"} and s.get("status") == "known" and s.get("canonical")]
    context = " ".join((folded_title, folded_summary, fold(" ".join(domains))))
    for entry in RULES:
        name = entry.title.search(folded_title)
        if not name:
            continue
        if entry.context and not entry.context.search(context):
            continue
        task = next((match for match in entry.duty.finditer(folded_summary)
                     if not NEGATED.search(folded_summary[max(0, match.start()-48):match.start()])), None)
        if task and (entry.code not in hints or entry.specific):
            hints[entry.code] = {"title": title[name.start():name.end()],
                                 "summary": summary[task.start():task.end()],
                                 "specific": entry.specific}
    return hints


def unrelated_context(job):
    """Avoid interpreting training, multi-role calls and non-ICT work as one IT job."""
    title, summary = fold(job.get("title")), fold(job.get("summary"))
    if re.search(r"\b(?:academy|akademia|vzdelavaci)\b", title) and re.search(r"\b(?:learning|participants|trainees)\b", summary):
        return True
    # A slash alone can denote a hybrid role or a gender variant. Only
    # abstain on a broad recruitment call when the description offers choices.
    roles = sum(bool(re.search(expr, title)) for expr in
                (r"\b(developer|vyvojar)\b", r"\b(analyst|analytik)\b", r"\btester\b"))
    if roles >= 3 and re.search(r"\b(or|alebo) (testing|analysis|development|testovanie|vyvoj|analyza)\b", summary):
        return True
    # Generic aliases ("tester", "architect") also occur in other industries.
    if re.search(r"\b(construction|building architect|civil engineer|mechanical engineer|stavieb|"
                 r"electronics manufacturing|electronic products|food quality|industrial equipment)\b", title + " " + summary):
        if not re.search(r"\b(software|softver\w*|firmware|embedded|cloud|web|api|plc|ict)\b", title + " " + summary):
            return True
    if (re.search(r"\b(?:safety|physical protection|physical security)\b", summary)
            and re.search(r"\b(?:security|safety|bezpecnost\w*|ochrany)\b", title)):
        return not re.search(r"cyber|information security|network security|\bsoc\b|\bsiem\b", title + " " + summary)
    if "supplier contracts" in summary and re.search(IT_SUPPORT, title):
        return not re.search(r"technical support|troubleshoot|help ?desk|support tickets", summary)
    return False
