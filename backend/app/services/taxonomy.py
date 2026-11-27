"""Skill taxonomy: canonical skills, aliases, families (for partial-credit matching), roles and prerequisites.

Format of SKILL_TABLE rows:  canonical | category | family | alias1, alias2, ...
"""
import re
from dataclasses import dataclass
from functools import lru_cache

SKILL_TABLE = """
python|language|python-lang|python3
java|language|jvm|java se
javascript|language|js-lang|js, ecmascript, es6
typescript|language|js-lang|ts
go|language|systems-lang|golang
rust|language|systems-lang|
c++|language|systems-lang|cpp
c#|language|dotnet|csharp, c sharp
c|language|systems-lang|
kotlin|language|jvm|
swift|language|apple|
scala|language|jvm|
ruby|language|ruby-lang|
php|language|php-lang|
r|language|stats-lang|
sql|language|sql-lang|
bash|language|scripting|shell scripting, zsh
html|frontend|web-markup|html5
css|frontend|web-markup|css3
react|frontend|ui-framework|react.js, reactjs
vue|frontend|ui-framework|vue.js, vuejs
angular|frontend|ui-framework|angularjs
svelte|frontend|ui-framework|sveltekit
next.js|frontend|react-meta|nextjs
tailwind css|frontend|css-framework|tailwind, tailwindcss
redux|frontend|state-mgmt|redux toolkit
webpack|frontend|bundler|
vite|frontend|bundler|
jest|testing|js-testing|
cypress|testing|e2e-testing|
playwright|testing|e2e-testing|
selenium|testing|e2e-testing|
pytest|testing|py-testing|
junit|testing|jvm-testing|
node.js|backend|js-runtime|nodejs, node
express|backend|node-framework|express.js, expressjs
nestjs|backend|node-framework|nest.js
fastapi|backend|py-web|
django|backend|py-web|django rest framework, drf
flask|backend|py-web|
spring boot|backend|jvm-web|spring, springboot
asp.net|backend|dotnet-web|asp.net core, aspnet
ruby on rails|backend|ruby-web|rails
laravel|backend|php-web|
rest api|backend|api-style|rest, restful, restful apis, rest apis
graphql|backend|api-style|
grpc|backend|api-style|
microservices|backend|architecture|microservice
websockets|backend|realtime|websocket
postgresql|database|sql-db|postgres, psql
mysql|database|sql-db|mariadb
sqlite|database|sql-db|
sql server|database|sql-db|mssql, t-sql
oracle|database|sql-db|oracle db
mongodb|database|nosql-db|mongo
redis|database|kv-store|
dynamodb|database|nosql-db|
cassandra|database|nosql-db|
elasticsearch|database|search-engine|opensearch
pgvector|database|vector-db|
pinecone|database|vector-db|
weaviate|database|vector-db|
milvus|database|vector-db|
qdrant|database|vector-db|
chromadb|database|vector-db|chroma
sqlalchemy|backend|orm|
prisma|backend|orm|
kafka|data|messaging|apache kafka
rabbitmq|data|messaging|
celery|backend|task-queue|
aws|cloud|cloud-provider|amazon web services, ec2, s3, lambda
azure|cloud|cloud-provider|microsoft azure
gcp|cloud|cloud-provider|google cloud, google cloud platform
docker|devops|containers|containers, containerization
kubernetes|devops|orchestration|k8s
terraform|devops|iac|infrastructure as code
ansible|devops|iac|
helm|devops|orchestration|
ci/cd|devops|ci-cd|cicd, continuous integration, continuous delivery, continuous deployment
github actions|devops|ci-cd|
gitlab ci|devops|ci-cd|
jenkins|devops|ci-cd|
linux|devops|os|unix
nginx|devops|web-server|
prometheus|devops|observability|
grafana|devops|observability|
datadog|devops|observability|
opentelemetry|devops|observability|
git|tools|vcs|github, gitlab
jira|tools|pm-tools|
figma|tools|design-tools|
pandas|data|py-data|
numpy|data|py-data|
scipy|data|py-data|
spark|data|big-data|apache spark, pyspark
hadoop|data|big-data|
airflow|data|orchestration-data|apache airflow
dbt|data|analytics-eng|
snowflake|data|warehouse|
bigquery|data|warehouse|
redshift|data|warehouse|
databricks|data|big-data|
etl|data|pipelines|data pipelines, data pipeline, elt
tableau|data|bi-tools|
power bi|data|bi-tools|powerbi
looker|data|bi-tools|
excel|data|spreadsheet|microsoft excel
data visualization|data|analytics|data viz
statistics|data|analytics|statistical analysis, statistical modeling
a/b testing|data|analytics|ab testing, experimentation
machine learning|ai|ml-core|ml
deep learning|ai|ml-core|neural networks
scikit-learn|ai|ml-lib|sklearn, scikit learn
pytorch|ai|dl-framework|torch
tensorflow|ai|dl-framework|keras
xgboost|ai|ml-lib|lightgbm, gradient boosting
nlp|ai|ml-domain|natural language processing
computer vision|ai|ml-domain|opencv
llm|ai|genai|llms, large language models, large language model
generative ai|ai|genai|genai, gen ai
rag|ai|genai|retrieval augmented generation, retrieval-augmented generation
langchain|ai|genai-framework|llamaindex, llama-index
prompt engineering|ai|genai|prompt design
fine-tuning|ai|genai|finetuning, fine tuning, lora
vector search|ai|genai|semantic search, embeddings, vector database, vector databases
hugging face|ai|ml-lib|huggingface, transformers
mlops|ai|ml-ops|model deployment, model serving
mlflow|ai|ml-ops|
reinforcement learning|ai|ml-core|
agile|practice|process|
scrum|practice|process|kanban
tdd|practice|quality|test-driven development
unit testing|practice|quality|unit tests
system design|practice|architecture|distributed systems, software architecture
code review|practice|quality|code reviews
oauth|security|auth|oauth2, openid connect, oidc
jwt|security|auth|json web tokens
owasp|security|appsec|application security
penetration testing|security|appsec|pentesting, pen testing
siem|security|secops|splunk
react native|mobile|mobile-framework|
flutter|mobile|mobile-framework|dart
android|mobile|mobile-platform|
ios|mobile|mobile-platform|
leadership|soft|leadership|team leadership, people management
mentoring|soft|leadership|mentorship, coaching
communication|soft|communication|stakeholder management, cross-functional
"""

# Special-case regexes where a plain word-boundary match would be wrong or noisy.
SPECIAL_PATTERNS = {
    "go": r"\bGolang\b|\bGo(?=\s*[,/;)])|(?<=[,/(]\s)Go\b|(?<=[,/(])Go\b|\bGo\s+(?:programming|developer|engineer|services)\b",
    "r": r"\bR\s+(?:programming|language|studio)\b|\bR(?=\s*[,/;)]\s*(?:python|sql|sas|matlab|stata))|(?<=python,\s)R\b|(?<=python/)R\b|(?:,|\band|/)\s*R(?=\s*[,.;)/]|\s*$)",
    "c": r"(?<![\w+#.])C(?=\s*[,/;)])(?!\+|#)|\bC\s+programming\b|\bC/C\+\+",
    "ios": r"\biOS\b",
    "excel": r"\b(?:Microsoft\s+)?Excel\b",
    "oracle": r"\bOracle\s+(?:DB|database|SQL|PL/SQL)\b|\bPL/SQL\b",
    "express": r"\bExpress(?:\.js|js)\b|\bNode(?:\.js)?\s*(?:/|,|\+)\s*Express\b",
    "node.js": r"\bNode\.?js\b|\bNode(?=\s*[,/;)])",
    "swift": r"\bSwift(?:UI)?\b",
    "ruby": r"\bRuby\b(?!\s+on\s+Rails)",
    "chromadb": r"\bChroma(?:DB)?\b",
    "spark": r"\b(?:Apache\s+)?(?:Py)?Spark\b",
    "kafka": r"\b(?:Apache\s+)?Kafka\b",
    "rest api": r"\bREST(?:ful)?(?:\s+APIs?)?\b",
    "shell": r"\bshell\s+script(?:ing)?\b",
    "bash": r"\bbash\b|\bshell\s+script(?:ing)?\b|\bzsh\b",
}


@dataclass(frozen=True)
class Skill:
    name: str
    category: str
    family: str
    aliases: tuple[str, ...]


@lru_cache
def skills() -> dict[str, Skill]:
    out: dict[str, Skill] = {}
    for line in SKILL_TABLE.strip().splitlines():
        name, cat, fam, aliases = (p.strip() for p in line.split("|"))
        al = tuple(a.strip() for a in aliases.split(",") if a.strip())
        out[name] = Skill(name, cat, fam, al)
    return out


def _alias_regex(alias: str) -> str:
    return r"(?<![\w+#.\-])" + re.escape(alias) + r"(?![\w+#\-]|\.\w)"


@lru_cache
def _compiled() -> list[tuple[str, re.Pattern]]:
    """One compiled pattern per skill. Special patterns are case-sensitive; others case-insensitive."""
    out: list[tuple[str, re.Pattern]] = []
    for name, sk in skills().items():
        if name in SPECIAL_PATTERNS:
            out.append((name, re.compile(SPECIAL_PATTERNS[name])))
            # still allow explicit multi-word aliases case-insensitively
            extra = [a for a in sk.aliases if len(a) > 3]
            if extra:
                out.append((name, re.compile("|".join(_alias_regex(a) for a in extra), re.I)))
        else:
            alts = [sk.name, *sk.aliases]
            out.append((name, re.compile("|".join(_alias_regex(a) for a in sorted(alts, key=len, reverse=True)), re.I)))
    return out


def extract_skills(text: str) -> dict[str, int]:
    """Return {canonical_skill: mention_count} found in text."""
    found: dict[str, int] = {}
    for name, pat in _compiled():
        n = len(pat.findall(text))
        if n:
            found[name] = found.get(name, 0) + n
    return found


def family_of(skill: str) -> str:
    sk = skills().get(skill)
    return sk.family if sk else ""


def category_of(skill: str) -> str:
    sk = skills().get(skill)
    return sk.category if sk else "other"


# Prerequisites used to order learning plans.
PREREQS = {
    "kubernetes": ["docker", "linux"], "helm": ["kubernetes"], "terraform": ["cloud-any"],
    "pytorch": ["python", "machine learning"], "tensorflow": ["python", "machine learning"],
    "deep learning": ["machine learning"], "machine learning": ["python", "statistics"],
    "scikit-learn": ["python"], "pandas": ["python"], "numpy": ["python"],
    "llm": ["python"], "rag": ["llm", "vector search"], "langchain": ["llm", "python"],
    "fine-tuning": ["pytorch", "llm"], "mlops": ["docker", "machine learning"],
    "next.js": ["react"], "redux": ["react"], "react": ["javascript"], "typescript": ["javascript"],
    "react native": ["react"], "fastapi": ["python"], "django": ["python"], "flask": ["python"],
    "spring boot": ["java"], "airflow": ["python", "etl"], "dbt": ["sql"], "spark": ["python", "sql"],
    "pgvector": ["postgresql"], "graphql": ["rest api"], "microservices": ["docker", "rest api"],
}

DIFFICULTY_WEEKS = {
    "language": 6, "frontend": 3, "backend": 3, "database": 2, "cloud": 4, "devops": 3, "data": 3,
    "ai": 5, "testing": 1, "tools": 1, "practice": 3, "security": 4, "mobile": 6, "soft": 4,
}


@dataclass(frozen=True)
class RoleProfile:
    name: str
    aliases: tuple[str, ...]
    core: tuple[str, ...]
    nice: tuple[str, ...]


ROLES: dict[str, RoleProfile] = {r.name: r for r in [
    RoleProfile("Backend Engineer", ("backend", "back-end", "back end", "server-side", "api developer"),
                ("python", "sql", "rest api", "postgresql", "docker", "git"),
                ("redis", "kubernetes", "aws", "microservices", "ci/cd", "system design", "fastapi", "kafka")),
    RoleProfile("Frontend Engineer", ("frontend", "front-end", "front end", "ui engineer", "web developer"),
                ("javascript", "typescript", "react", "html", "css", "git"),
                ("next.js", "jest", "tailwind css", "redux", "graphql", "cypress", "figma")),
    RoleProfile("Full-Stack Engineer", ("full-stack", "full stack", "fullstack"),
                ("javascript", "typescript", "react", "node.js", "sql", "rest api", "git"),
                ("postgresql", "docker", "aws", "ci/cd", "graphql", "next.js")),
    RoleProfile("Data Scientist", ("data scientist", "data science", "applied scientist"),
                ("python", "sql", "statistics", "machine learning", "pandas", "scikit-learn"),
                ("pytorch", "a/b testing", "data visualization", "spark", "nlp", "mlflow")),
    RoleProfile("Machine Learning Engineer", ("ml engineer", "machine learning engineer", "mlops"),
                ("python", "machine learning", "pytorch", "docker", "sql", "git"),
                ("tensorflow", "kubernetes", "mlops", "aws", "mlflow", "deep learning", "spark")),
    RoleProfile("AI / LLM Engineer", ("ai engineer", "llm engineer", "generative ai", "genai", "prompt engineer", "nlp engineer"),
                ("python", "llm", "rag", "vector search", "prompt engineering", "rest api"),
                ("langchain", "fastapi", "pgvector", "fine-tuning", "docker", "hugging face", "pytorch")),
    RoleProfile("Data Engineer", ("data engineer", "analytics engineer", "etl developer"),
                ("python", "sql", "etl", "airflow", "spark", "postgresql"),
                ("kafka", "dbt", "snowflake", "aws", "docker", "databricks", "bigquery")),
    RoleProfile("Data Analyst", ("data analyst", "business analyst", "bi analyst", "analytics"),
                ("sql", "excel", "data visualization", "statistics", "tableau"),
                ("python", "power bi", "pandas", "looker", "a/b testing", "r")),
    RoleProfile("DevOps / Platform Engineer", ("devops", "sre", "site reliability", "platform engineer", "infrastructure engineer"),
                ("linux", "docker", "kubernetes", "terraform", "ci/cd", "aws", "git"),
                ("ansible", "prometheus", "grafana", "python", "bash", "helm", "github actions")),
    RoleProfile("Mobile Engineer", ("mobile", "android developer", "ios developer", "mobile engineer"),
                ("git", "rest api", "react native", "kotlin", "swift"),
                ("flutter", "android", "ios", "typescript", "ci/cd", "graphql")),
    RoleProfile("QA / Test Automation Engineer", ("qa engineer", "sdet", "test automation", "quality engineer"),
                ("selenium", "python", "unit testing", "ci/cd", "git", "rest api"),
                ("cypress", "playwright", "pytest", "jira", "agile", "sql")),
    RoleProfile("Security Engineer", ("security engineer", "appsec", "cybersecurity", "infosec"),
                ("linux", "owasp", "python", "oauth", "penetration testing", "aws"),
                ("siem", "bash", "docker", "kubernetes", "terraform")),
]}


def match_role(text: str) -> RoleProfile | None:
    t = text.lower()
    best, best_len = None, 0
    for r in ROLES.values():
        for a in (r.name.lower(), *r.aliases):
            if a in t and len(a) > best_len:
                best, best_len = r, len(a)
    return best


def seniority_from_title(title: str) -> str | None:
    t = title.lower()
    if re.search(r"\b(intern|internship|trainee|graduate|entry[- ]level|junior|jr\.?)\b", t):
        return "junior"
    if re.search(r"\b(principal|staff|distinguished|head of|director|vp)\b", t):
        return "staff"
    if re.search(r"\b(lead|manager)\b", t):
        return "lead"
    if re.search(r"\b(senior|sr\.?)\b", t):
        return "senior"
    return None


def detect_seniority(title: str, years: float | None = None) -> str:
    """Title keywords win; otherwise infer from years (tenure alone never implies lead/staff)."""
    by_title = seniority_from_title(title)
    if by_title:
        return by_title
    if years is not None:
        return "junior" if years < 2 else "mid" if years < 5 else "senior"
    return "mid"


SENIORITY_ORDER = ["junior", "mid", "senior", "lead", "staff"]
