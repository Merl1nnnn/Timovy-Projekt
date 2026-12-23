"""Pydantic schemas for a job posting.

JobExtraction is what the LLM returns (its JSON Schema is passed to the model as structured output).
  Fields are phrased the way they literally appear on the page (workplace_type instead of remote: bool):
  a 7B model makes far fewer mistakes on such fields than on derived ones.
JobPosting is the final record per the spec (remote: bool, language: sk|en, source_url).
  parser/normalize.py converts JobExtraction -> JobPosting.
JobPosting field semantics match data/ground_truth.json (docs/JOURNAL.md, stage 1).
"""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Seniority = Literal["junior", "medior", "senior", "lead"]
EmploymentType = Literal["full_time", "part_time", "contract"]
# Role by the main content of the duties (definitions in parser/extract.py and the annotation guide).
Specialization = Literal["Backend", "Frontend", "Fullstack", "Mobile", "DevOps/Cloud", "Data/BI/ML", "QA/Testing",
                         "Security", "Sysadmin/Network", "Support", "ERP/CRM", "Management/Analysis", "Other"]
SenioritySource = Literal["title", "experience"]
WorkplaceType = Literal["on-site", "hybrid", "remote"]
Education = Literal["secondary", "bachelor", "master", "phd"]


class _SalaryCheck(BaseModel):
    salary_min: int | None
    salary_max: int | None
    salary_currency: str | None

    @model_validator(mode="after")
    def _check_salary(self) -> Any:
        if self.salary_min is not None and self.salary_max is not None and self.salary_min > self.salary_max:
            raise ValueError("salary_min must be <= salary_max")
        if self.salary_currency is not None:
            self.salary_currency = self.salary_currency.upper()
        return self


class JobExtraction(_SalaryCheck):
    # extra="forbid" -> additionalProperties: false in the schema (required by structured outputs).
    # No field has a default -> all of them are in "required"; nullable via `| None`.
    # Field order = the order in which the model generates the JSON.
    model_config = ConfigDict(extra="forbid")

    title: str = Field(description="Job title exactly as written on the page, not translated")
    company: str
    location: str | None = Field(description="City only, canonical Slovak spelling; null if fully remote")
    workplace_type: WorkplaceType
    employment_type: EmploymentType | None
    specialization: Specialization | None = Field(description="Role by the main content of the duties")
    ai_focus: bool = Field(description="AI/ML is the product or the main subject of the work, not just a tool")
    # Quotes are not requested from the LLM: with them qwen2.5:7b lists far fewer skills (dev F1 0.50 instead
    # of 0.61) and about a third of the quotes do not name the skill. parser/sections.py:place_skill finds them.
    required_skills: list[str] = Field(description="Short skill names (1-4 words) from the requirements")
    nice_to_have_skills: list[str] = Field(description="Short skill names marked as an advantage / a plus")
    min_experience_years: int | None = Field(description="Minimum years of required experience; null if not stated")
    education: Education | None = Field(description="Minimum required education; null if not stated")
    salary_min: int | None = Field(description="Monthly gross salary lower bound")
    salary_max: int | None = Field(description="Monthly gross salary upper bound; null for 'from X'")
    salary_currency: str | None = Field(description="ISO 4217 code, e.g. EUR")
    # Last on purpose: the summary is generated after all factual fields and does not affect them.
    summary: str = Field(description="2-3 sentences in English: what the job is about")
    # language is deliberately not requested from the LLM: qwen2.5:7b kept answering "Slovak" for English
    # postings (0.38-0.56 accuracy). The rule parser/normalize.py:detect_language sets the language.
    # seniority is not requested either: the model invents a level when the title has none (0.48 accuracy
    # on the gold set). Rules set it: from the title, otherwise from the stated years of experience.


SkillStatus = Literal["kept", "unsupported", "experience", "too_long", "language", "trait", "empty"]
SkillList = Literal["required", "nice"]


class RawSkill(BaseModel):
    """One skill as the LLM (or a rule) returned it, before any dictionary.

    Canonical names are built from these after parsing (skills/), so the dictionary can change
    without a re-parse.
    """
    raw: str  # exactly as returned
    source: Literal["llm", "rule"]  # rule: human languages found by parser/rules.py
    llm_list: SkillList | None  # the list the LLM put it in (None for rule skills)
    skill: str | None  # after parser/normalize.py:normalize_skill
    status: SkillStatus  # kept, or why the parser left it out
    list: SkillList | None  # final list for kept skills
    quote: str | None  # the page line that names it, if found


class JobPosting(_SalaryCheck):
    title: str
    company: str
    location: str | None
    remote: bool  # true for both fully remote and hybrid work
    employment_type: EmploymentType | None
    seniority: Seniority | None
    seniority_source: SenioritySource | None = None  # "experience": derived from the years, the title names no level
    specialization: Specialization | None
    ai_focus: bool = False  # AI/ML is the product or the main subject of the work
    required_skills: list[str]  # required skills (technical + English/Slovak/Scrum/Communication)
    nice_to_have_skills: list[str]  # nice-to-have ("výhodou", "a plus"); never overlap with required
    # skill -> short quote from the page that names it
    skill_evidence: dict[str, str]
    # Returned by the LLM but not named on the page, or only among duties, benefits or the company description.
    unsupported_skills: list[str]
    # Every skill the LLM returned, kept or not, with its raw spelling (input for skills/ canonicalisation).
    skills_raw: list[RawSkill] = Field(default_factory=list)
    min_experience_years: int | None
    education: Education | None
    salary_min: int | None
    salary_max: int | None
    salary_currency: str | None
    summary: str
    language: Literal["sk", "en"]
    source_url: str


def llm_json_schema() -> dict[str, Any]:
    """JSON Schema for structured output (shared by Ollama and Claude)."""
    return JobExtraction.model_json_schema()
