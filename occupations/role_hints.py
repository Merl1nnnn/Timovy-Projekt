"""Local role expressions. Both a title and an independent job description must match."""
import re
from unicodedata import normalize

# These expressions supplement the official aliases, never the ESCO catalogue itself.
# Return the matched phrases so analysts can inspect the basis for the suggestion.
RULES = (
    ("2514.2.2", r"\b(?:ios|android|mobile) (?:developer|engineer)\b", r"\b(?:ios|android|mobile) (?:applications?|apps?)\b"),
    ("2512.4", r"\b(?:java|python|ruby|golang|c#|c\+\+|sw) developer\b", r"\b(?:develop\w*|implement\w*)\b.{0,65}?\b(?:features?|software|applications?|engines?|services?)\b"),
    ("2511.16", r"\bintegration consultant\b", r"\b(?:implement\w*|configur\w*|design\w*)\b.{0,65}?\bintegrations?\b"),
    ("2511.10", r"\b(?:sap|erp|crm) consultant\b", r"\b(?:implementation|configur\w*|business processes|process improvements)\b"),
    ("2511.20", r"\bdata engineering\b", r"\b(?:data pipelines?|integrating (?:various )?data sources|etl|elt)\b"),
    ("2511.11", r"\bai systems? engineer\b", r"\b(?:ai agents?|llm agents?|neural networks?)\b"),
    ("2522.1", r"\b(?:it|system|systemovy) administrator\b", r"\b(?:windows server|linux|servers)\b"),
    ("3512.4", r"\b(?:it support|aplikacnej podpory|application support)\b", r"\b(?:application support|troubleshooting|desktop support)\b"),
    ("3512.1", r"\b(?:help ?desk|service (?:desk|descu))\b", r"\b(?:resolving technical issues|user support|support tickets)\b"),
    ("2512.7", r"\bplatform engineer\b", r"\bci/cd pipelines?\b"),
    ("2522.1.1", r"\b(?:network engineer|sietovy inzinier)\b", r"\b(?:manag\w*|configur\w*|maintain\w*)\b.{0,35}?\bnetwork infrastructure\b"),
)


def fold(text):
    return normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()


def role_hints(job):
    title, summary = fold(job.get("title")), fold(job.get("summary"))
    hints = {}
    for code, role, duties in RULES:
        name = re.search(role, title)
        task = re.search(duties, summary) if name else None
        if task:
            hints[code] = {"title": name.group(), "summary": task.group()}
    return hints


def unrelated_context(job):
    """Distinguish IT work from safety, course listings and contract administration."""
    title, summary = fold(job.get("title")), fold(job.get("summary"))
    if re.search(r"\b(?:academy|akademia|vzdelavaci)\b", title) and re.search(r"\b(?:learning|participants|trainees)\b", summary):
        return True
    if job.get("specialization") == "Security" and re.search(r"\b(?:safety|physical protection|physical security)\b", summary):
        return not re.search(r"cyber|information security|network security|\bsoc\b|\bsiem\b", title + " " + summary)
    if job.get("specialization") == "Support" and "supplier contracts" in summary:
        return not re.search(r"technical support|troubleshoot|help ?desk|support tickets", summary)
    return False
