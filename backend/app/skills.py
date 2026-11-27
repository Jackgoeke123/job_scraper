"""Skill taxonomy used to profile a resume and score postings.

Each entry maps a canonical display name to the surface forms that should count
as a mention. Matching is done on word boundaries over lowercased text, so
short or symbol-heavy aliases ("c++", "go") need the explicit regex guards in
matching.py rather than a bare substring test.
"""

SKILLS: dict[str, list[str]] = {
    # Languages
    "Python": ["python"],
    "Java": ["java"],
    "JavaScript": ["javascript", "js"],
    "TypeScript": ["typescript", "ts"],
    "C": ["c language", "c programming"],
    "C++": ["c++", "cpp"],
    "C#": ["c#", "csharp", ".net"],
    "Go": ["golang", "go lang"],
    "Rust": ["rust"],
    "Ruby": ["ruby"],
    "PHP": ["php"],
    "Swift": ["swift"],
    "Kotlin": ["kotlin"],
    "Scala": ["scala"],
    "R": ["r language"],
    "MATLAB": ["matlab"],
    "Assembly": ["assembly", "x86", "arm assembly"],
    "Bash": ["bash", "shell scripting", "zsh"],
    "SQL": ["sql"],
    "HTML": ["html"],
    "CSS": ["css"],

    # Frontend
    "React": ["react", "react.js", "reactjs"],
    "Next.js": ["next.js", "nextjs"],
    "Vue": ["vue", "vue.js"],
    "Angular": ["angular"],
    "Svelte": ["svelte"],
    "Tailwind": ["tailwind", "tailwindcss"],
    "Redux": ["redux"],

    # Backend / frameworks
    "FastAPI": ["fastapi", "fast api"],
    "Flask": ["flask"],
    "Django": ["django"],
    "Node.js": ["node.js", "nodejs", "node js"],
    "Express": ["express.js", "expressjs"],
    "Spring": ["spring boot", "spring framework"],
    "GraphQL": ["graphql"],
    "REST API": ["rest api", "restful", "rest apis"],
    "gRPC": ["grpc"],
    "Microservices": ["microservice", "microservices"],

    # Cloud / infra
    "AWS": ["aws", "amazon web services", "ec2", "s3 bucket", "lambda function"],
    "Azure": ["azure", "microsoft azure"],
    "GCP": ["gcp", "google cloud"],
    "Docker": ["docker", "containerization"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Terraform": ["terraform"],
    "CI/CD": ["ci/cd", "continuous integration", "continuous deployment", "jenkins"],
    "Linux": ["linux", "ubuntu", "debian", "unix"],
    "Git": ["git", "github", "gitlab", "version control"],

    # Data
    "PostgreSQL": ["postgresql", "postgres"],
    "MySQL": ["mysql"],
    "MongoDB": ["mongodb", "mongo"],
    "Redis": ["redis"],
    "Supabase": ["supabase"],
    "BigQuery": ["bigquery", "big query"],
    "Snowflake": ["snowflake"],
    "Spark": ["spark", "pyspark"],
    "Airflow": ["airflow"],
    "ETL": ["etl", "elt", "data pipeline", "data pipelines"],
    "Pandas": ["pandas", "numpy"],
    "Tableau": ["tableau"],
    "Power BI": ["power bi", "powerbi"],
    "Jupyter": ["jupyter", "notebook"],
    "Data Analysis": ["data analysis", "data analytics", "analytics"],
    "Statistics": ["statistics", "statistical", "regression", "probability"],
    "Machine Learning": ["machine learning", "ml model", "deep learning", "pytorch", "tensorflow", "scikit"],
    "LLM": ["llm", "llms", "large language model", "genai", "generative ai", "prompt engineering", "rag"],

    # Security
    "Cybersecurity": ["cybersecurity", "cyber security", "information security", "infosec"],
    "Penetration Testing": ["penetration testing", "pen testing", "pentest", "ethical hacking", "red team"],
    "Vulnerability Management": ["vulnerability", "vulnerabilities", "cve", "cvss", "patch management"],
    "Network Security": ["network security", "firewall", "ids", "ips", "tcp/ip", "nmap", "packet"],
    "Application Security": ["application security", "appsec", "secure coding", "owasp", "sast", "dast"],
    "Cloud Security": ["cloud security", "iam", "zero trust", "cspm"],
    "Incident Response": ["incident response", "soc", "siem", "splunk", "threat hunting", "forensics"],
    "Cryptography": ["cryptography", "encryption", "tls", "pki", "libsodium"],
    "Threat Intelligence": ["threat intelligence", "threat modeling", "mitre att&ck"],
    "Risk Assessment": ["risk assessment", "risk management", "security audit", "compliance", "soc 2", "nist"],
    "Identity & Access": ["sso", "single sign-on", "oauth", "saml", "okta", "authentication", "authorization"],
    "Kali Linux": ["kali", "kali linux", "metasploit", "burp suite", "wireshark"],

    # Finance / quant
    "Quantitative Analysis": ["quantitative", "quant research", "quantitative analysis"],
    "Trading": ["trading", "trader", "execution quality", "market making", "order book"],
    "Market Data": ["market data", "tick data", "market microstructure", "liquidity"],
    "Financial Modeling": ["financial modeling", "valuation", "dcf", "portfolio"],
    "Risk Analytics": ["risk analytics", "var model", "transaction cost"],
    "Bloomberg": ["bloomberg"],
    "Accounting": ["accounting", "gaap", "financial reporting"],
    "Investments": ["investments", "asset management", "equities", "fixed income"],
    "Fintech": ["fintech", "payments", "banking", "crypto", "blockchain", "defi"],

    # Practice / process
    "Agile": ["agile", "scrum", "sprint", "kanban", "jira", "linear tickets"],
    "Testing": ["unit test", "unit testing", "pytest", "junit", "test coverage", "qa"],
    "System Design": ["system design", "distributed systems", "architecture", "scalability"],
    "Object-Oriented Design": ["object-oriented", "object oriented", "ood", "design patterns"],
    "Technical Writing": ["technical writing", "documentation", "runbook"],
    "Excel": ["excel", "spreadsheet", "vlookup", "pivot table"],
    "Figma": ["figma", "wireframe", "prototyping"],
}

# Title keywords grouped into job families. Used to judge whether a posting's
# title is the kind of role the resume points at.
TITLE_FAMILIES: dict[str, list[str]] = {
    "software": ["software engineer", "software developer", "swe", "backend", "back-end",
                 "frontend", "front-end", "full stack", "fullstack", "platform engineer",
                 "developer", "engineer i", "engineer ii"],
    "security": ["security engineer", "security analyst", "cybersecurity", "information security",
                 "appsec", "application security", "penetration tester", "security consultant",
                 "soc analyst", "threat", "grc", "security operations"],
    "data": ["data analyst", "data scientist", "data engineer", "analytics engineer",
             "business intelligence", "machine learning engineer"],
    "quant": ["quantitative", "quant", "trading", "trader", "execution", "research analyst"],
    "finance": ["financial analyst", "investment", "risk analyst", "treasury", "fp&a"],
    "product": ["product manager", "program manager", "technical program", "solutions engineer",
                "consultant", "business analyst"],
}

# Titles that almost always mean the posting is not an early-career fit.
SENIOR_MARKERS = [
    "senior", "staff", "principal", "lead", "director", "head of", "vp ",
    "vice president", "manager", "architect", "chief", "distinguished", "fellow",
    "sr.", "sr ", " ii i", "iii", "executive",
]
