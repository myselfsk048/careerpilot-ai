"""Generate synthetic sample jobs (fictional companies, deterministic) so the app can be explored without real data.

    python -m scripts.seed_sample_jobs            # add ~60 shared sample jobs
    python -m scripts.seed_sample_jobs --reset    # remove previous sample jobs first

All companies and postings are invented for demonstration. Nothing here is scraped or copied from real listings.
"""
import argparse
import random

from sqlalchemy import delete

from app.db import SessionLocal
from app.models import Job
from app.services.ingest import DuplicateJob, create_job

COMPANIES = ["Quillbright", "Tallowfield Systems", "Marrow & Finch", "Lumenhaus", "Orbitrail", "Kestrel Foundry",
             "Pinecrest Digital", "Saltmarsh Analytics", "Vantablue", "Copperline Labs", "Ironwood AI", "Harborlight",
             "Zephyr Works", "Brightloom", "Cinder & Co", "Driftwood Data", "Emberly", "Foxglove Cloud", "Gridmark", "Halcyon Stack"]
LOCATIONS = [("Bengaluru, India", False), ("Mumbai, India", False), ("Pune, India", False), ("Hyderabad, India", False),
             ("London, UK", False), ("Berlin, Germany", False), ("Austin, USA", False), ("Toronto, Canada", False),
             ("Remote - Worldwide", True), ("Remote - India", True), ("Remote - Europe", True)]

# role template: title, summary, core skills, nice skills, (usd salary band by level)
ROLE_TEMPLATES = [
    ("Backend Engineer", "design and run the APIs and services behind our product", ["python", "fastapi", "postgresql", "rest api", "docker"], ["redis", "kafka", "aws", "kubernetes", "ci/cd", "microservices"]),
    ("Backend Engineer", "build scalable services in Java and own them in production", ["java", "spring boot", "sql", "rest api", "microservices"], ["kafka", "kubernetes", "aws", "redis"]),
    ("Frontend Engineer", "craft fast, accessible interfaces for our customers", ["javascript", "typescript", "react", "css", "html"], ["next.js", "jest", "tailwind css", "graphql", "cypress"]),
    ("Full-Stack Engineer", "ship features end to end across our web app and API", ["typescript", "react", "node.js", "postgresql", "rest api"], ["docker", "aws", "graphql", "next.js", "ci/cd"]),
    ("Data Scientist", "turn messy data into models that drive product decisions", ["python", "sql", "statistics", "machine learning", "pandas", "scikit-learn"], ["pytorch", "a/b testing", "spark", "data visualization", "nlp"]),
    ("Machine Learning Engineer", "train, evaluate and deploy ML models at scale", ["python", "machine learning", "pytorch", "docker", "sql"], ["mlops", "kubernetes", "aws", "mlflow", "spark", "tensorflow"]),
    ("AI Engineer", "build LLM-powered features with retrieval and evaluation", ["python", "llm", "rag", "vector search", "prompt engineering", "fastapi"], ["pgvector", "langchain", "docker", "fine-tuning", "hugging face"]),
    ("Data Engineer", "build reliable batch and streaming data pipelines", ["python", "sql", "etl", "airflow", "postgresql"], ["spark", "kafka", "dbt", "snowflake", "aws", "docker"]),
    ("Data Analyst", "answer business questions with data and clear dashboards", ["sql", "excel", "data visualization", "statistics", "tableau"], ["python", "power bi", "looker", "a/b testing", "pandas"]),
    ("DevOps Engineer", "automate infrastructure and keep our platform reliable", ["linux", "docker", "kubernetes", "terraform", "ci/cd", "aws"], ["ansible", "prometheus", "grafana", "python", "github actions", "helm"]),
    ("Mobile Engineer", "build polished mobile apps used by thousands of people", ["react native", "typescript", "rest api", "git"], ["kotlin", "swift", "graphql", "ci/cd", "jest"]),
    ("QA Automation Engineer", "own test automation and release quality", ["selenium", "python", "unit testing", "ci/cd", "rest api"], ["cypress", "playwright", "pytest", "jira", "sql"]),
    ("Security Engineer", "harden our systems and review code for vulnerabilities", ["owasp", "linux", "python", "oauth", "aws"], ["penetration testing", "siem", "docker", "terraform", "kubernetes"]),
]
LEVELS = [("Junior", "junior", 0, (45, 70)), ("", "mid", 3, (70, 105)), ("Senior", "senior", 5, (105, 150)), ("Lead", "lead", 8, (140, 185))]


def generate(seed: int = 7, n: int = 60) -> list[dict]:
    rng = random.Random(seed)
    jobs = []
    for i in range(n):
        title, blurb, core, nice = ROLE_TEMPLATES[i % len(ROLE_TEMPLATES)]
        lvl_prefix, lvl, yrs, (lo, hi) = rng.choice(LEVELS)
        company = rng.choice(COMPANIES)
        loc, remote = rng.choice(LOCATIONS)
        req = rng.sample(core, k=min(len(core), rng.randint(4, len(core))))
        pref = rng.sample(nice, k=min(len(nice), rng.randint(2, 4)))
        full_title = f"{lvl_prefix} {title}".strip()
        pay = f"{lo + rng.randint(0, 8)}k - {hi + rng.randint(0, 10)}k"
        body = (
            f"{company} is hiring a {full_title} to {blurb}.\n\n"
            f"What you'll do\n- Collaborate with product and design to deliver features every sprint\n"
            f"- Take ownership of quality, performance and documentation\n- Review code and share knowledge with the team\n\n"
            f"What you bring\n- {yrs}+ years of relevant experience\n- Hands-on skills with {', '.join(req)}\n"
            f"- Clear communication and a bias for shipping\n\n"
            f"Nice to have\n- Experience with {', '.join(pref)}\n\n"
            f"Compensation: ${pay} USD.{' This is a remote-first role.' if remote else ''}"
        )
        jobs.append({"title": full_title, "company": company, "location": loc, "remote": remote, "description": body,
                     "seniority": lvl, "source": "sample"})
    return jobs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="delete existing sample jobs first")
    ap.add_argument("--count", type=int, default=60)
    args = ap.parse_args()
    with SessionLocal() as db:
        if args.reset:
            db.execute(delete(Job).where(Job.owner_id.is_(None), Job.source == "sample"))
            db.commit()
        made = dup = 0
        for j in generate(n=args.count):
            try:
                create_job(db, None, j)
                made += 1
            except DuplicateJob:
                dup += 1
        print(f"Created {made} sample jobs ({dup} duplicates skipped).")


if __name__ == "__main__":
    main()
