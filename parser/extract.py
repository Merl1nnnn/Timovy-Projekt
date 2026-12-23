"""JobPosting extraction from page text via an LLM: prompt, Pydantic validation, retry."""

from pydantic import ValidationError

from parser.llm import LLMClient, Message
from parser.normalize import normalize
from parser.schema import JobExtraction, JobPosting, llm_json_schema

MAX_RETRIES = 2  # extra attempts after the first one

SYSTEM_PROMPT = """You extract structured data from one IT job posting page. Return ONLY a JSON object matching the schema.
Ignore cookie banners, navigation, and the "Podobné ponuky" / "People also viewed" list of other jobs.

TITLE / COMPANY
- title: copy the main job title character by character, e.g. "Senior Java vývojár (m/ž)". NEVER translate it.
- company: employer name exactly as written.

WHERE / HOW
- location: city only, Slovak spelling with diacritics (Bratislava, Košice, Žilina). null if fully remote.
- workplace_type: "remote" if fully remote (Remote, práca z domu, anywhere); "hybrid" if Hybrid or some days of home office per week ("Možnosť home office", "days per week from home"); otherwise "on-site".
- employment_type: copy the label from the page: "Full-time" / "plný úväzok" / "TPP" -> full_time; "Part-time" / "skrátený" / "čiastočný úväzok" -> part_time; "Contract" / "Contractor" / "B2B" / "živnosť" / "kontrakt" -> contract.

ROLE
- specialization: the role, by the main content of the duties, not by the programming language. Exactly one of:
  Backend (server-side development, APIs, integrations); Frontend (web client side); Fullstack (both back end and front end);
  Mobile (iOS/Android apps); DevOps/Cloud (CI/CD, builds and deployments, Kubernetes, cloud, infrastructure as code);
  Data/BI/ML (data engineering, BI and reporting, data analytics, ML/data science); QA/Testing (testing, test design, test automation);
  Security (cybersecurity, SOC, network and application security); Sysadmin/Network (administering servers, systems and networks, installing and configuring infrastructure);
  Support (user and application support, L1-L3; not administration of IT contracts); ERP/CRM (enterprise business platforms such as SAP, Dynamics, Anaplan, including consultants and key users);
  Management/Analysis (IT management: directors, product/service/process owners; business and system analysts; IT purchasing and contracts);
  Other (non-IT roles: sales, logistics, legal, design).
- ai_focus: true if AI/ML is the product or the main subject of the work: developing, integrating or deploying AI systems, including infrastructure built for ML/AI workloads. false if AI is a tool used in the work, only an advantage / nice-to-have, or one of many topics of the role.

SKILLS - take them ONLY from the requirements part (Požiadavky, Požadujeme, Must have, Requirements, Who we're looking for, What you bring, Čo by si mal/a ovládať, "Ďalšie znalosti" / "Other knowledge", or a sentence like "Hľadáme..." / "We are looking for..."). NEVER from duties (Náplň práce, What you'll do, Čo budeš robiť) or benefits.
- A skill is a SHORT name (1-4 words) of a programming language, technology, tool, framework, platform, protocol or method: "Python", "Spring Boot", "Active Directory", "SIEM", "ITIL". Never a task or a whole sentence ("analýza zraniteľnosti", "writing documentation"), never a personality trait ("team player", "analytical thinking").
- nice_to_have_skills: items under a "Výhodou je" / "Nice to have" / "Bonus points" / "Plusové body" heading, or items marked with (výhodou), (plus), (bonus), (nice to have), "– a plus", "– nice to have", or after "Výhodou je znalosť" / "It's a plus if you know".
- required_skills: every other requirement item that is a skill. A skill must not be in both lists.
- Non-technical requirements: include them ONLY if the page explicitly asks for them, and name them "Scrum" (Scrum/agile experience) or "Communication" (communication skills). Do not list human languages such as English.
- Write skills with standard names: js -> JavaScript, k8s -> Kubernetes, postgres -> PostgreSQL, keep ".NET" and "TYPO3" as written.

EXPERIENCE / EDUCATION
- min_experience_years: minimum years of experience required ("min. 3 roky praxe", "3+ years", "Počet rokov praxe: 4", "Number of years of experience: 4"). For a range "2-4 years" use 2. null if no number of years is given.
- education: the MINIMUM required education. "Stredoškolské (s maturitou)" / "Secondary" -> secondary; "Vysokoškolské I. stupňa" / "Bachelor" / generic "university degree" / "VŠ" -> bachelor; "Vysokoškolské II. stupňa" / "Master" / "Ing." / "Mgr." -> master; "Vysokoškolské III. stupňa" / "PhD" -> phd. null if not stated or only mentioned as an advantage.

SALARY
- salary_min / salary_max: monthly gross integers. "od X" / "From X" -> salary_min=X, salary_max=null. No salary -> all three salary fields null. salary_currency: "EUR".

SUMMARY
- summary: 2-3 short sentences IN ENGLISH about what the person will do and in which product, team or domain. Use only facts from the page; no salary, benefits, contact details or marketing phrases."""


class ExtractionError(RuntimeError):
    def __init__(self, message: str, attempts: int, last_output: str) -> None:
        super().__init__(message)
        self.attempts = attempts
        self.last_output = last_output


def extract(client: LLMClient, page_text: str, source_url: str,
            page_title: str | None = None) -> tuple[JobPosting, int]:
    """Returns (normalized JobPosting, number of attempts). page_title: the title from the page markup, if any."""
    schema = llm_json_schema()
    messages: list[Message] = [{"role": "user", "content": f"Job posting page text:\n\n{page_text}"}]
    raw = ""
    for attempt in range(1, MAX_RETRIES + 2):
        raw = client.complete(SYSTEM_PROMPT, messages, schema)
        try:
            ex = JobExtraction.model_validate_json(raw)
        except ValidationError as e:
            if attempt > MAX_RETRIES:
                raise ExtractionError(f"невалідний JSON після {attempt} спроб: {e}", attempt, raw) from e
            # Send the model its reply and the validation error so it can fix it.
            messages += [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": "Your JSON failed validation:\n"
                                            f"{e}\nReturn the corrected JSON object only."},
            ]
            continue
        return normalize(ex, source_url, page_text, page_title), attempt
    raise AssertionError("unreachable")
