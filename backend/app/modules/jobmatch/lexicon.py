"""Curated skill/tool vocabulary for rule-based job matching.

Canonical term -> aliases. Matching is case-insensitive and boundary-aware so that "Java" does not
match "JavaScript" and "C" is never matched on its own. At runtime the vocabulary is extended with
the user's own skill and technology names, so domain-specific terms still match.
"""
from __future__ import annotations

import re
from functools import lru_cache

_ALIASES: dict[str, tuple[str, ...]] = {
    # languages
    "Python": (), "Java": (), "JavaScript": ("js", "ecmascript"), "TypeScript": ("ts",), "Go": ("golang",),
    "Rust": (), "C++": ("cpp",), "C#": ("c sharp", "csharp"), "Ruby": (), "PHP": (), "Kotlin": (), "Swift": (),
    "Scala": (), "R": (), "MATLAB": (), "Julia": (), "Perl": (), "Bash": ("shell scripting",), "PowerShell": (),
    "SQL": (), "Dart": (), "Elixir": (), "Haskell": (), "Lua": (), "Objective-C": (), "Solidity": (),
    "HTML": ("html5",), "CSS": ("css3",), "Sass": ("scss",), "GraphQL": (), "VBA": (), "COBOL": (), "Fortran": (),
    # web / frameworks
    "React": ("react.js", "reactjs"), "Next.js": ("nextjs",), "Vue.js": ("vue", "vuejs"), "Nuxt": (),
    "Angular": ("angularjs",), "Svelte": (), "Redux": (), "Tailwind CSS": ("tailwind",), "Bootstrap": (),
    "jQuery": (), "Node.js": ("node", "nodejs"), "Express": ("express.js",), "NestJS": (), "Deno": (), "Bun": (),
    "Django": (), "Flask": (), "FastAPI": (), "Spring": ("spring boot",), "Ruby on Rails": ("rails",),
    "Laravel": (), "Symfony": (), ".NET": ("dotnet", "asp.net", ".net core"), "Blazor": (), "Phoenix": (),
    "React Native": (), "Flutter": (), "SwiftUI": (), "Jetpack Compose": (), "Xamarin": (), "Ionic": (),
    "Electron": (), "WebAssembly": ("wasm",), "REST": ("rest api", "restful", "rest apis"), "gRPC": (),
    "WebSockets": ("websocket",), "OAuth": ("oauth2", "oauth 2.0"), "OpenAPI": ("swagger",), "Vite": (),
    "Webpack": (), "Storybook": (), "Jest": (), "Vitest": (), "Cypress": (), "Playwright": (), "Selenium": (),
    "pytest": (), "JUnit": (), "Mocha": (), "Testing Library": ("react testing library",),
    # data / ML / AI
    "Machine Learning": ("ml",), "Deep Learning": (), "Natural Language Processing": ("nlp",),
    "Computer Vision": ("cv models",), "Large Language Models": ("llm", "llms"), "Generative AI": ("genai", "gen ai"),
    "Retrieval-Augmented Generation": ("rag",), "Prompt Engineering": (), "Reinforcement Learning": (),
    "Data Science": (), "Data Engineering": (), "Data Analysis": ("data analytics",), "Statistics": (),
    "MLOps": (), "Feature Engineering": (), "A/B Testing": ("ab testing", "experimentation"),
    "PyTorch": (), "TensorFlow": (), "Keras": (), "scikit-learn": ("sklearn", "scikit learn"), "XGBoost": (),
    "LightGBM": (), "Hugging Face": ("transformers",), "LangChain": (), "OpenCV": (), "spaCy": (), "NLTK": (),
    "Pandas": (), "NumPy": (), "SciPy": (), "Polars": (), "Jupyter": (), "MLflow": (), "Kubeflow": (),
    "Airflow": ("apache airflow",), "dbt": (), "Spark": ("apache spark", "pyspark"), "Hadoop": (), "Kafka": ("apache kafka",),
    "Flink": (), "Databricks": (), "Snowflake": (), "BigQuery": (), "Redshift": (), "ETL": ("elt",),
    "Data Warehousing": ("data warehouse",), "Tableau": (), "Power BI": ("powerbi",), "Looker": (),
    "Excel": ("microsoft excel",), "SAS": (), "SPSS": (), "Stata": (),
    # databases
    "PostgreSQL": ("postgres",), "MySQL": (), "SQL Server": ("mssql", "microsoft sql server"), "Oracle": (),
    "SQLite": (), "MongoDB": ("mongo",), "Redis": (), "Elasticsearch": ("elastic search", "opensearch"),
    "Cassandra": (), "DynamoDB": (), "Neo4j": (), "Firebase": (), "Supabase": (), "Pinecone": (),
    "Vector Databases": ("vector database", "vector db"),
    # cloud / devops
    "AWS": ("amazon web services",), "Azure": ("microsoft azure",), "Google Cloud": ("gcp", "google cloud platform"),
    "Docker": ("containers", "containerization"), "Kubernetes": ("k8s",), "Helm": (), "Terraform": (),
    "Ansible": (), "Pulumi": (), "CloudFormation": (), "CI/CD": ("ci cd", "continuous integration", "continuous delivery"),
    "GitHub Actions": (), "GitLab CI": (), "Jenkins": (), "CircleCI": (), "ArgoCD": ("argo cd",), "Git": (),
    "Linux": (), "Unix": (), "Nginx": (), "Apache": (), "Serverless": ("lambda", "aws lambda"), "Microservices": (),
    "Prometheus": (), "Grafana": (), "Datadog": (), "Splunk": (), "ELK": ("elk stack",), "OpenTelemetry": (),
    "Site Reliability Engineering": ("sre",), "Infrastructure as Code": ("iac",), "Networking": (), "TCP/IP": (),
    "DNS": (), "Load Balancing": (), "Observability": (),
    # security
    "Cybersecurity": ("cyber security", "information security", "infosec"), "Penetration Testing": ("pentesting", "pen testing"),
    "SIEM": (), "SOC": ("security operations",), "IAM": ("identity and access management",), "Zero Trust": (),
    "OWASP": (), "Threat Modeling": ("threat modelling",), "Vulnerability Management": (), "Incident Response": (),
    "ISO 27001": (), "SOC 2": (), "NIST": (), "GDPR": (), "HIPAA": (), "PCI DSS": ("pci-dss",), "Encryption": (),
    "Cryptography": (),
    # design
    "Figma": (), "Sketch": (), "Adobe XD": (), "Photoshop": ("adobe photoshop",), "Illustrator": ("adobe illustrator",),
    "InDesign": (), "After Effects": (), "Premiere Pro": (), "Blender": (), "UX Design": ("user experience",),
    "UI Design": ("user interface design",), "User Research": (), "Usability Testing": (), "Prototyping": (),
    "Wireframing": (), "Design Systems": ("design system",), "Accessibility": ("a11y", "wcag"), "Interaction Design": (),
    "Information Architecture": (), "Visual Design": (), "Motion Design": (),
    # product / project / business
    "Product Management": (), "Product Strategy": (), "Roadmapping": ("roadmap",), "Agile": (), "Scrum": (),
    "Kanban": (), "Jira": (), "Confluence": (), "Asana": (), "Trello": (), "Project Management": (),
    "Program Management": (), "PMP": (), "PRINCE2": (), "Stakeholder Management": (), "Requirements Gathering": (),
    "Business Analysis": (), "Process Improvement": (), "Lean": (), "Six Sigma": (), "Change Management": (),
    "Risk Management": (), "Budgeting": ("budget management",), "Forecasting": (), "Financial Modeling": ("financial modelling",),
    "Financial Analysis": (), "Accounting": (), "Bookkeeping": (), "IFRS": (), "GAAP": (), "Auditing": ("audit",),
    "Tax": ("taxation",), "SAP": (), "Oracle ERP": (), "NetSuite": (), "QuickBooks": (), "Xero": (),
    "Salesforce": (), "HubSpot": (), "CRM": (), "ERP": (), "Supply Chain": (), "Procurement": (), "Logistics": (),
    "Inventory Management": (), "Operations Management": (),
    # marketing / sales / content
    "SEO": ("search engine optimization", "search engine optimisation"), "SEM": (), "Google Analytics": ("ga4",),
    "Google Ads": ("adwords",), "Content Marketing": (), "Email Marketing": (), "Social Media Marketing": (),
    "Copywriting": (), "Brand Strategy": (), "Marketing Automation": (), "Growth Marketing": (), "Market Research": (),
    "Public Relations": (), "Lead Generation": (), "Account Management": (), "Business Development": (),
    "Negotiation": (), "Customer Success": (), "B2B Sales": (), "SaaS": (), "Technical Writing": (), "Editing": (),
    # people / soft skills commonly listed as requirements
    "Leadership": ("team leadership",), "Mentoring": ("mentorship", "coaching"), "Communication": ("communication skills",),
    "Collaboration": ("cross-functional collaboration", "teamwork"), "Problem Solving": ("problem-solving",),
    "Presentation": ("presentation skills", "public speaking"), "Recruiting": ("recruitment", "talent acquisition"),
    "People Management": ("line management", "team management"), "Customer Service": (),
    # healthcare / education / other common professional terms
    "Patient Care": (), "Clinical Research": (), "EHR": ("electronic health records", "emr"), "Teaching": (),
    "Curriculum Development": (), "Training": ("training delivery",), "AutoCAD": (), "SolidWorks": (), "Revit": (),
    "BIM": (), "CAD": (), "PLC": (), "Embedded Systems": (), "IoT": ("internet of things",), "Blockchain": (),
    "Unity": (), "Unreal Engine": (), "Game Development": (), "Robotics": (), "ROS": (),
    # AI platforms, agents and LLM tooling
    "Azure OpenAI": ("azure openai service",), "Azure AI Foundry": ("ai foundry", "azure ai studio"),
    "Azure AI Search": ("azure cognitive search",), "Semantic Kernel": (), "AutoGen": (), "LangGraph": (),
    "LlamaIndex": ("llama index", "llama-index"), "CrewAI": ("crew ai",),
    "AI Agents": ("agentic ai", "ai agent", "multi-agent systems", "agentic workflows"),
    "Model Context Protocol": ("mcp", "mcp servers"), "OpenAI API": ("openai",), "Ollama": (), "vLLM": (),
    "Prompt Flow": ("promptflow",), "LLM Evaluation": ("llm evals",), "Fine-tuning": ("fine tuning", "lora", "qlora", "peft"),
    "Speech Recognition": ("speech to text", "speech-to-text"), "Weaviate": (), "Qdrant": (), "ChromaDB": (),
    "Milvus": (), "pgvector": (), "Streamlit": (), "Gradio": (), "Pydantic": (), "Microsoft Purview": ("purview",),
    "Microsoft Fabric": (), "Power Automate": (), "Power Apps": ("powerapps",),
    # engineering practice, data and IT
    "DevOps": (), "NoSQL": (), "Azure DevOps": (), "OpenShift": (), "Data Visualization": ("data visualisation",),
    "Data Pipelines": ("data pipeline",), "Data Modeling": ("data modelling",), "Data Governance": (),
    "Business Intelligence": (), "ServiceNow": (), "Active Directory": (), "ITIL": (), "VMware": (),
    "Test Automation": ("automated testing",), "Unit Testing": (), "Test-Driven Development": ("tdd",),
    "System Design": (), "Software Architecture": (), "Design Patterns": (), "Code Review": ("code reviews",),
    "Object-Oriented Programming": ("oop",), "SharePoint": (), "Microsoft Office": ("ms office", "office 365", "microsoft 365"),
    "PowerPoint": ("microsoft powerpoint",), "Workday": (), "Payroll": (), "Zendesk": (), "Mailchimp": (),
    "Digital Marketing": (), "Data Protection": ("data privacy",), "Regulatory Compliance": (),
    "Instructional Design": (), "E-Learning": ("elearning",), "Nursing": (), "First Aid": (), "Risk Assessment": (),
    "Vendor Management": ("supplier management",), "Contract Management": (),
    "Quality Management": ("quality management systems",), "ISO 9001": (),
    # more people skills
    "Strategic Planning": (), "Conflict Resolution": (), "Critical Thinking": (), "Time Management": (),
    "Attention to Detail": ("detail-oriented",), "Adaptability": (), "Analytical Skills": ("analytical thinking",),
    "Written Communication": (), "Facilitation": ("workshop facilitation",),
    # spoken languages (job ads often ask for these; answered into the Languages section)
    "English": (), "Arabic": (), "French": (), "German": (), "Dutch": (), "Spanish": (), "Portuguese": (),
    "Italian": (), "Japanese": (), "Korean": (), "Mandarin": ("mandarin chinese",), "Cantonese": (), "Hindi": (),
    "Urdu": (), "Bengali": ("bangla",), "Tamil": (), "Telugu": (), "Malayalam": (), "Tagalog": ("filipino",),
    "Russian": (), "Turkish": (), "Polish": (), "Persian": ("farsi",), "Swedish": (), "Greek": (), "Hebrew": (),
}

# Requirement kinds for the "Do you have this experience?" questions.
SPOKEN_LANGUAGES = frozenset({
    "English", "Arabic", "French", "German", "Dutch", "Spanish", "Portuguese", "Italian", "Japanese", "Korean",
    "Mandarin", "Cantonese", "Hindi", "Urdu", "Bengali", "Tamil", "Telugu", "Malayalam", "Tagalog", "Russian",
    "Turkish", "Polish", "Persian", "Swedish", "Greek", "Hebrew",
})
SOFT_SKILLS = frozenset({
    "Leadership", "Mentoring", "Communication", "Collaboration", "Problem Solving", "Presentation",
    "Stakeholder Management", "People Management", "Customer Service", "Negotiation", "Change Management",
    "Strategic Planning", "Conflict Resolution", "Critical Thinking", "Time Management", "Attention to Detail",
    "Adaptability", "Analytical Skills", "Written Communication", "Facilitation",
})
# Common words that only count as a skill when written as a proper noun ("Polish", not "polish").
_PROPER_ONLY = frozenset({"R", "Go", "SAS", "Lean", "Tax", "Apache", "Oracle", "Unity", "Training", "Swift", "Spring",
                          "Workday", "Microsoft Fabric"}) | SPOKEN_LANGUAGES


def term_kind(term: str) -> str:
    """'language' (spoken languages), 'soft' (people skills) or 'skill'."""
    if term in SPOKEN_LANGUAGES:
        return "language"
    return "soft" if term in SOFT_SKILLS else "skill"


def _pattern(term: str) -> str:
    escaped = re.escape(term.lower()).replace(r"\ ", r"[\s-]+")
    # Boundaries that work for terms ending/starting with symbols (C++, .NET, C#)
    return rf"(?<![a-z0-9+#.]){escaped}(?![a-z0-9+#])"


@lru_cache(maxsize=1)
def base_vocabulary() -> dict[str, tuple[str, ...]]:
    return dict(_ALIASES)


def build_matcher(extra_terms: list[str] | tuple[str, ...] = (),
                  extra_aliases: dict[str, tuple[str, ...]] | None = None) -> list[tuple[str, re.Pattern]]:
    """Return [(canonical, compiled pattern)] for the base vocabulary plus user-specific terms.

    ``extra_aliases`` maps a user's skill name to the other names job ads use for it ("also known as"), so an
    ad that says "PVA" is matched to the user's "Copilot Studio".
    """
    vocab = {k: tuple(v) for k, v in base_vocabulary().items()}
    owner = {k.lower(): k for k in vocab}
    for canonical, alias_list in vocab.items():
        owner.update({a.lower(): canonical for a in alias_list})
    for t in extra_terms:
        t = t.strip()
        if 2 <= len(t) <= 60 and t.lower() not in owner:
            vocab[t] = ()
            owner[t.lower()] = t
    for name, aliases in (extra_aliases or {}).items():
        name = name.strip()
        if not 2 <= len(name) <= 60:
            continue
        canonical = owner.get(name.lower())
        if canonical is None:
            vocab[name] = ()
            canonical = owner[name.lower()] = name
        for a in aliases:
            a = a.strip()
            if 2 <= len(a) <= 60 and a.lower() not in owner:
                vocab[canonical] = (*vocab[canonical], a)
                owner[a.lower()] = canonical
    out = []
    # Longest first so "React Native" wins over "React", "Machine Learning" over "Learning".
    for canonical in sorted(vocab, key=len, reverse=True):
        names = [canonical, *vocab[canonical]]
        pat = "|".join(_pattern(n) for n in sorted(set(names), key=len, reverse=True) if len(n) >= 1)
        out.append((canonical, re.compile(pat, re.I)))
    return out


def find_terms(text: str, matcher: list[tuple[str, re.Pattern]]) -> list[str]:
    """Canonical terms found in text, without overlapping matches, in order of first appearance."""
    taken: list[tuple[int, int]] = []
    found: dict[str, int] = {}
    for canonical, pat in matcher:
        for m in pat.finditer(text):
            if canonical in _PROPER_ONLY and not _ambiguous_ok(canonical, text, m):
                continue
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            taken.append((m.start(), m.end()))
            found.setdefault(canonical, m.start())
    return sorted(found, key=found.get)  # type: ignore[arg-type]


def _ambiguous_ok(term: str, text: str, m: re.Match) -> bool:
    """Short or common-word terms only count when written as a proper noun or in a tech list."""
    raw = text[m.start():m.end()]
    if term in ("R", "Go"):
        # Require exact casing and list-like context: "Python, R" / "Go and Rust".
        if raw != term:
            return False
        ctx = text[max(0, m.start() - 3): m.end() + 3]
        return bool(re.search(r"[,/(]|\band\b|\bor\b", ctx)) or ctx.strip() == term
    return raw[:1].isupper()


def term_pattern(term: str, aliases: tuple[str, ...] = ()) -> re.Pattern:
    vocab = base_vocabulary()
    names = [term, *vocab.get(term, ()), *aliases]
    return re.compile("|".join(_pattern(n) for n in sorted(set(names), key=len, reverse=True)), re.I)
