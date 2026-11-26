"""Kompetenslexikon (svenska + engelska) och extraktion av kompetenser ur text.

Varje kompetens har ett kanoniskt namn och en lista av alias. Ett alias som slutar
med "*" får även matcha som förled i sammansatta ord (t.ex. "python*" matchar
"Pythonutvecklare"). Lägg gärna till egna kompetenser via profilfilen.
"""

from __future__ import annotations

import re
from functools import lru_cache

SKILLS: dict[str, list[str]] = {
    # Programmering
    "Python": ["python*"],
    "Java": ["java", "javautvecklare", "javautveckling"],
    "JavaScript": ["javascript*", "js", "ecmascript"],
    "TypeScript": ["typescript*"],
    "C#": ["c#", "csharp"],
    "C++": ["c++", "cpp"],
    "C (språk)": ["c-programmering", "programmering i c", "embedded c"],
    "Go (golang)": ["golang", "go-utveckling"],
    "Rust": ["rust"],
    "Kotlin": ["kotlin*"],
    "Swift": ["swift"],
    "PHP": ["php*"],
    "Ruby": ["ruby", "ruby on rails", "rails"],
    "R (språk)": ["rstudio", "r-programmering", "programmeringsspråket r", "tidyverse"],
    "Scala": ["scala"],
    "MATLAB": ["matlab*"],
    "Bash/Shell": ["bash", "shell scripting", "skalskript", "powershell"],
    ".NET": [".net", "dotnet", "asp.net", ".net core"],
    # Webb / ramverk
    "React": ["react", "react.js", "reactjs", "react native"],
    "Angular": ["angular"],
    "Vue": ["vue", "vue.js", "vuejs"],
    "Node.js": ["node.js", "nodejs"],
    "Django": ["django"],
    "Flask": ["flask"],
    "FastAPI": ["fastapi"],
    "Spring": ["spring boot", "spring framework"],
    "HTML/CSS": ["html", "css", "html5", "css3", "sass", "tailwind"],
    "REST API": ["rest api", "rest-api", "restful", "api-utveckling", "api design"],
    "GraphQL": ["graphql"],
    # Data / AI
    "SQL": ["sql*", "t-sql", "pl/sql", "postgresql", "postgres", "mysql", "sql server", "mssql"],
    "NoSQL": ["nosql", "mongodb", "cassandra", "dynamodb", "redis"],
    "Power BI": ["power bi", "powerbi", "dax"],
    "Tableau": ["tableau"],
    "Qlik": ["qlik", "qlikview", "qlik sense"],
    "Excel": ["excel", "excelkunskaper", "pivottabeller", "pivot tables", "vba"],
    "Dataanalys": ["dataanalys", "data analysis", "data analytics", "analytiker", "analyst", "dataanalytiker"],
    "Machine Learning": ["machine learning", "maskininlärning", "ml", "scikit-learn", "sklearn", "xgboost"],
    "AI/LLM": ["ai", "artificiell intelligens", "llm", "generativ ai", "generative ai", "genai", "nlp", "prompt engineering"],
    "Deep Learning": ["deep learning", "pytorch", "tensorflow", "keras", "neurala nätverk", "neural networks"],
    "Pandas/NumPy": ["pandas", "numpy"],
    "Spark": ["spark", "pyspark", "databricks"],
    "Data Engineering": ["data engineering", "dataingenjör", "data engineer", "etl", "elt", "datapipelines", "data pipelines", "dbt", "airflow"],
    "Data Warehouse": ["data warehouse", "datalager", "snowflake", "bigquery", "redshift", "synapse"],
    "Statistik": ["statistik", "statistics", "statistisk analys", "statistical analysis"],
    # Moln / drift
    "AWS": ["aws*", "amazon web services"],
    "Azure": ["azure*", "microsoft azure"],
    "GCP": ["gcp", "google cloud"],
    "Docker": ["docker*", "containers", "containrar"],
    "Kubernetes": ["kubernetes", "k8s", "openshift"],
    "Terraform": ["terraform", "infrastructure as code", "iac"],
    "CI/CD": ["ci/cd", "cicd", "github actions", "gitlab ci", "jenkins", "azure devops", "continuous integration"],
    "Linux": ["linux*", "unix"],
    "Git": ["git", "github", "gitlab", "versionshantering", "version control"],
    "DevOps": ["devops*"],
    "IT-säkerhet": ["it-säkerhet", "informationssäkerhet", "cybersäkerhet", "cyber security", "cybersecurity", "information security", "iso 27001"],
    "Nätverk": ["nätverk", "networking", "tcp/ip", "cisco", "brandväggar", "firewall"],
    "Testning": ["testning", "testautomation", "test automation", "testing", "qa", "unit testing", "enhetstester", "selenium", "cypress", "playwright"],
    "Mikrotjänster": ["mikrotjänster", "microservices"],
    "Systemarkitektur": ["systemarkitektur", "software architecture", "arkitektur", "solution architecture", "lösningsarkitektur"],
    # Affärssystem
    "SAP": ["sap*"],
    "Salesforce": ["salesforce"],
    "Microsoft Dynamics": ["dynamics 365", "microsoft dynamics", "navision", "business central"],
    "CRM": ["crm", "crm-system", "hubspot"],
    "Office 365": ["office 365", "microsoft 365", "ms office", "office-paketet", "sharepoint", "microsoft teams"],
    # Metoder / ledarskap
    "Agilt arbetssätt": ["agil*", "agile", "agila metoder"],
    "Scrum": ["scrum*", "scrum master"],
    "Kanban": ["kanban"],
    "SAFe (Scaled Agile)": ["scaled agile", "safe framework", "safe-ramverket"],
    "Projektledning": ["projektledning", "projektledare", "project management", "project manager", "pmp", "prince2", "projektstyrning"],
    "Produktägare": ["produktägare", "product owner", "produktledning", "product management", "product manager"],
    "Ledarskap": ["ledarskap", "leadership", "personalansvar", "chef", "team lead", "teamledare", "people management"],
    "Förändringsledning": ["förändringsledning", "change management", "förändringsarbete"],
    "Verksamhetsutveckling": ["verksamhetsutveckling", "business development", "processutveckling", "process improvement", "lean"],
    "Kravanalys": ["kravanalys", "kravställning", "requirements analysis", "business analysis", "affärsanalys", "verksamhetsanalys"],
    "UX/UI": ["ux", "ui", "user experience", "användarupplevelse", "figma", "interaktionsdesign", "ux-design", "ui-design"],
    "Stakeholder management": ["stakeholder management", "intressenthantering", "stakeholders", "intressenter"],
    # Ekonomi / affär
    "Redovisning": ["redovisning", "bokföring", "accounting", "bokslut", "ifrs", "k3"],
    "Controlling": ["controller", "controlling", "budget", "budgetering", "prognos", "forecasting", "ekonomisk uppföljning"],
    "Ekonomi": ["ekonomi", "finance", "finans", "ekonomistyrning"],
    "Löneadministration": ["löneadministration", "lönespecialist", "lönekonsult", "payroll"],
    "Inköp": ["inköp", "upphandling", "procurement", "purchasing", "lou"],
    "Logistik": ["logistik", "supply chain", "lager", "warehouse", "transport"],
    "Försäljning": ["försäljning", "sales", "säljare", "account manager", "key account", "b2b", "b2c", "affärsutveckling"],
    "Marknadsföring": ["marknadsföring", "marketing", "digital marknadsföring", "seo", "sem", "google ads", "content marketing", "sociala medier", "social media"],
    "Kommunikation": ["kommunikation", "communication", "pr", "copywriting", "kommunikatör"],
    "Kundservice": ["kundservice", "customer service", "kundtjänst", "customer support", "kundsupport", "customer success"],
    "HR": ["hr", "human resources", "rekrytering", "recruitment", "kompetensförsörjning", "arbetsrätt"],
    "Juridik": ["juridik", "jurist", "legal", "avtalsrätt", "gdpr", "compliance", "regelefterlevnad"],
    "Administration": ["administration", "administratör", "koordinator", "coordinator", "assistent"],
    # Vård / övrigt
    "Vård": ["sjuksköterska", "undersköterska", "vård", "omsorg", "nurse", "healthcare"],
    "Pedagogik": ["pedagogik", "lärare", "undervisning", "teaching", "förskollärare"],
    "Byggnation": ["bygg", "byggledare", "construction", "platschef", "projektering", "autocad", "revit", "bim"],
    "Elteknik": ["elektriker", "elteknik", "elinstallation", "automation", "plc"],
    "Mekanik/CAD": ["cad", "solidworks", "catia", "creo", "inventor", "maskinkonstruktion", "mechanical engineering"],
    # Svenska system, certifikat och yrkesspecifikt
    "Ekonomisystem": ["visma*", "fortnox", "hogia", "unit4", "agresso", "raindance", "ifs", "jeeves",
                      "monitor erp", "pyramid business", "ekonomisystem", "affärssystem", "erp", "bokio"],
    "Reskontra": ["leverantörsreskontra", "kundreskontra", "reskontra", "accounts payable", "accounts receivable"],
    "Fakturering": ["fakturering", "fakturahantering", "invoicing", "billing"],
    "Moms & skatt": ["moms", "momsredovisning", "skattedeklaration", "deklarationer", "vat", "skatterätt"],
    "Journalsystem": ["journalsystem", "cosmic", "takecare", "melior", "pmo", "journalföring", "nationell patientöversikt"],
    "Legitimation (vård/skola)": ["legitimerad", "legitimation", "lärarlegitimation", "sjuksköterskelegitimation"],
    "ID06": ["id06"],
    "Truckkort": ["truckkort", "truckkörkort", "truckvana", "forklift"],
    "Heta arbeten": ["heta arbeten"],
    "C/CE-körkort": ["c-körkort", "ce-körkort", "yrkeskompetensbevis", "ykb"],
    "Arbetsmiljö": ["arbetsmiljö", "arbetsmiljöarbete", "sam", "bam", "work environment"],
    "Kvalitetsarbete": ["kvalitetsarbete", "kvalitetssäkring", "iso 9001", "quality assurance", "kvalitetsledning"],
    "Offentlig sektor": ["offentlig sektor", "kommunal verksamhet", "myndighet", "public sector", "förvaltningslagen"],
    "Socialt arbete": ["socionom", "socialt arbete", "biståndshandläggare", "handläggare", "lss", "socialtjänstlagen"],
    # Språk / övrigt
    "Svenska": ["svenska", "swedish"],
    "Engelska": ["engelska", "english"],
    "Tyska": ["tyska", "german"],
    "Franska": ["franska", "french"],
    "Spanska": ["spanska", "spanish"],
    "B-körkort": ["b-körkort", "körkort", "driver's license", "drivers license", "driving licence"],
}

_BOUNDARY_CHARS = "a-z0-9åäöéü"


def _alias_pattern(alias: str) -> str:
    prefix_ok = alias.endswith("*")
    alias = alias.rstrip("*").lower()
    body = re.escape(alias).replace(r"\ ", r"[\s\-]+")
    tail = rf"(?:[{_BOUNDARY_CHARS}]*)" if prefix_ok else rf"(?![{_BOUNDARY_CHARS}+#])"
    # Tillåt inte match mitt i ett ord (t.ex. "java" i "jjava")
    return rf"(?<![{_BOUNDARY_CHARS}]){body}{tail}"


@lru_cache(maxsize=32)
def _compiled(extra_items: tuple[tuple[str, tuple[str, ...]], ...] = ()) -> list[tuple[str, re.Pattern[str]]]:
    lexicon = dict(SKILLS)
    for name, aliases in extra_items:
        lexicon[name] = list(lexicon.get(name, [])) + list(aliases)
    compiled = []
    for name, aliases in lexicon.items():
        all_aliases = set(aliases) | {name.lower()}
        pattern = "|".join(_alias_pattern(a) for a in sorted(all_aliases, key=len, reverse=True))
        compiled.append((name, re.compile(pattern, re.IGNORECASE)))
    return compiled


def _extra_key(extra: dict[str, list[str]] | None) -> tuple[tuple[str, tuple[str, ...]], ...]:
    if not extra:
        return ()
    return tuple(sorted((k, tuple(v)) for k, v in extra.items()))


def extract_skills(text: str, extra: dict[str, list[str]] | None = None) -> set[str]:
    """Returnerar de kanoniska kompetenser som nämns i texten."""
    found = set()
    for name, pattern in _compiled(_extra_key(extra)):
        if pattern.search(text):
            found.add(name)
    return found


def canonical(skill: str, extra: dict[str, list[str]] | None = None) -> str:
    """Mappa ett fritt angivet kompetensnamn till kanoniskt namn om det finns."""
    hits = extract_skills(skill, extra)
    for name in hits:
        if name.lower() == skill.strip().lower():
            return name
    if len(hits) == 1:
        return next(iter(hits))
    return skill.strip()
