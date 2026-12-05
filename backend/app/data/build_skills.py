"""Génère skills.json : référentiel de compétences (nom canonique, catégorie, synonymes, compétences impliquées).

Format compact :  "Nom | alias1, alias2 | implique1, implique2"
Les noms d'une seule lettre ou très ambigus (C, R, Go) ne sont détectés que via leurs alias explicites.
À terme ce référentiel peut être enrichi avec ESCO (référentiel européen des compétences).
Exécuter :  python -m app.data.build_skills
"""
import json
from pathlib import Path

TECHNICAL = """
Python | python3 |
Java | java ee, jakarta ee, j2ee |
JavaScript | js, ecmascript, es6 |
TypeScript | ts |
C | langage c, c language, programmation c |
C++ | cpp, c plus plus |
C# | csharp, c sharp | .NET
Go | golang, langage go |
Rust | |
PHP | |
Ruby | |
Kotlin | |
Swift | |
Scala | |
R | langage r, r programming, rstudio, r studio |
MATLAB | |
Dart | |
Bash | shell, shell scripting, scripts shell | Linux
PowerShell | |
SQL | requêtes sql, sql queries |
NoSQL | |
HTML | html5 |
CSS | css3 |
Sass | scss |
Tailwind CSS | tailwind, tailwindcss | CSS
Bootstrap | | CSS
React | react.js, reactjs | JavaScript
Next.js | nextjs, next js | React, JavaScript
Vue.js | vue, vuejs, vue js | JavaScript
Nuxt | nuxt.js, nuxtjs | Vue.js
Angular | angularjs, angular js | TypeScript
Svelte | sveltekit | JavaScript
Redux | redux toolkit | React
jQuery | | JavaScript
Node.js | node, nodejs, node js | JavaScript
Express.js | expressjs, express js | Node.js
NestJS | nest.js, nest js | Node.js, TypeScript
Django | django rest framework, drf | Python
Flask | | Python
FastAPI | fast api | Python
Spring | spring boot, springboot, spring framework | Java
Hibernate | jpa | Java
Laravel | | PHP
Symfony | | PHP
Ruby on Rails | rails, ror | Ruby
.NET | dotnet, .net core, asp.net, asp.net core | C#
React Native | react-native | React
Flutter | | Dart
Android | android sdk, développement android | Kotlin
iOS | développement ios, swiftui | Swift
GraphQL | |
REST API | api rest, rest api, restful, api restful, web services, services web |
gRPC | |
Microservices | microservice, architecture microservices |
PostgreSQL | postgres, postgre sql |
MySQL | mariadb |
Oracle Database | oracle db, oracle, pl/sql, plsql | SQL
SQL Server | microsoft sql server, mssql, t-sql, tsql | SQL
SQLite | |
MongoDB | mongo | NoSQL
Redis | |
Elasticsearch | elastic search, elk, elastic stack |
Cassandra | | NoSQL
Firebase | |
Supabase | | PostgreSQL
Docker | conteneurisation, containerization, containers, conteneurs |
Kubernetes | k8s | Docker
Helm | | Kubernetes
Terraform | infrastructure as code, iac |
Ansible | |
Jenkins | | CI/CD
GitLab CI | gitlab-ci | CI/CD, Git
GitHub Actions | | CI/CD, Git
CI/CD | ci cd, intégration continue, continuous integration, déploiement continu, continuous delivery, continuous deployment |
Git | github, gitlab, bitbucket, gestion de versions, version control |
Linux | unix, ubuntu, debian, centos, red hat, rhel |
AWS | amazon web services, ec2, s3, lambda aws | Cloud
Azure | microsoft azure | Cloud
Google Cloud | gcp, google cloud platform | Cloud
Cloud | cloud computing, informatique en nuage |
DevOps | |
Nginx | |
RabbitMQ | |
Kafka | apache kafka |
Celery | | Python
Pandas | | Python
NumPy | | Python
scikit-learn | sklearn, scikit learn | Python, Machine Learning
TensorFlow | | Deep Learning, Python
Keras | | Deep Learning
PyTorch | torch | Deep Learning, Python
Machine Learning | apprentissage automatique, ml, apprentissage machine |
Deep Learning | apprentissage profond, réseaux de neurones, neural networks | Machine Learning
NLP | traitement du langage naturel, natural language processing, tal | Machine Learning
Computer Vision | vision par ordinateur, opencv | Deep Learning
LLM | large language models, grands modèles de langage, genai, ia générative, generative ai | NLP
Hugging Face | huggingface, transformers | NLP
LangChain | | LLM
spaCy | | NLP
Data Science | science des données | Statistiques
Data Analysis | analyse de données, data analyst, analyse des données |
Data Engineering | ingénierie des données, data engineer, etl, pipelines de données |
Big Data | |
Apache Spark | spark, pyspark | Big Data
Hadoop | hdfs, hive | Big Data
Airflow | apache airflow | Data Engineering
dbt | | SQL, Data Engineering
Power BI | powerbi, power bi desktop | Data Visualization
Tableau | | Data Visualization
Looker | looker studio | Data Visualization
Data Visualization | dataviz, visualisation de données, data visualisation |
Statistiques | statistics, statistique, statistical analysis, analyse statistique |
Excel | microsoft excel, ms excel, vba, tableaux croisés dynamiques, pivot tables |
Jupyter | jupyter notebook | Python
Selenium | | Test automation
Cypress | | Test automation
Playwright | | Test automation
Test automation | tests automatisés, automatisation des tests, test automatisé |
Unit testing | tests unitaires, unit tests, pytest, junit, jest |
QA | assurance qualité, quality assurance, tests logiciels, software testing |
Cybersecurity | cybersécurité, sécurité informatique, sécurité des systèmes d'information, ssi, information security |
Pentest | penetration testing, tests d'intrusion | Cybersecurity
Networking | réseaux, réseaux informatiques, tcp/ip, cisco, ccna |
UML | |
Merise | |
Design Patterns | patrons de conception |
OOP | poo, programmation orientée objet, object-oriented programming |
Agile | méthodes agiles, méthodologie agile, agilité |
Scrum | scrum master | Agile
Kanban | | Agile
Jira | | Agile
Figma | | UI Design
Adobe XD | | UI Design
Sketch | | UI Design
UI Design | ui, interface utilisateur, user interface |
UX Design | ux, expérience utilisateur, user experience, ux research, recherche utilisateur |
Photoshop | adobe photoshop |
Illustrator | adobe illustrator |
WordPress | | PHP
SEO | référencement naturel, search engine optimization |
SAP | sap erp, sap s/4hana |
Salesforce | |
ERP | progiciel de gestion intégré |
CRM | gestion de la relation client |
AutoCAD | |
SolidWorks | |
CATIA | |
Arduino | |
Embedded Systems | systèmes embarqués, embedded, électronique embarquée |
IoT | internet des objets, internet of things |
Blockchain | |
"""

BUSINESS = """
Marketing digital | digital marketing, marketing numérique, webmarketing, e-marketing |
Social Media | réseaux sociaux, community management, community manager, social media marketing |
Google Ads | adwords, sea | Marketing digital
Google Analytics | ga4 | Marketing digital
Content Marketing | marketing de contenu, création de contenu |
Vente | ventes, sales, techniques de vente, prospection commerciale |
Négociation | negotiation, négociation commerciale |
Business Development | développement commercial, business developer |
Service client | customer service, relation client, customer success, support client |
Comptabilité | accounting, comptabilité générale, comptable |
Finance | finance d'entreprise, corporate finance, analyse financière, financial analysis |
Contrôle de gestion | management control, controlling, contrôleur de gestion |
Audit | audit financier, audit interne, internal audit |
Fiscalité | taxation, fiscalité des entreprises, droit fiscal |
Ressources humaines | rh, human resources, gestion des ressources humaines, grh |
Recrutement | recruitment, talent acquisition, sourcing |
Paie | payroll, gestion de la paie |
Supply Chain | chaîne logistique, logistique, logistics |
Achats | procurement, purchasing, acheteur |
Gestion de projet | project management, chef de projet, pilotage de projet, gestion de projets |
PMP | | Gestion de projet
Lean | lean management, lean six sigma, six sigma |
Juridique | droit des affaires, droit du travail, juriste |
Rédaction | rédaction web, copywriting, writing, rédaction de contenu |
Traduction | translation |
"""

LANGUAGES = """
Français | french, francais, langue française |
Anglais | english, langue anglaise |
Arabe | arabic, langue arabe |
Espagnol | spanish |
Allemand | german, deutsch |
Italien | italian |
Amazigh | tamazight, berbère |
Chinois | chinese, mandarin |
"""

SOFT = """
Communication | communication orale, communication écrite, communication skills |
Travail en équipe | teamwork, team player, esprit d'équipe, travail d'équipe |
Leadership | |
Résolution de problèmes | problem solving, problem-solving, résolution des problèmes |
Autonomie | autonomous, autonome, self-starter |
Rigueur | rigoureux, rigoureuse, attention to detail, sens du détail |
Esprit d'analyse | analytical skills, esprit analytique, capacité d'analyse, analytical thinking |
Adaptabilité | adaptability, flexibilité, flexibility |
Gestion du temps | time management, gestion des priorités |
Créativité | creativity, créatif |
Esprit critique | critical thinking |
Prise de parole | public speaking, présentation orale |
"""

MANAGERIAL = """
Management d'équipe | team management, encadrement d'équipe, gestion d'équipe, people management, manager une équipe |
Gestion budgétaire | budget management, gestion de budget |
Stratégie | strategy, stratégie d'entreprise, business strategy |
Conduite du changement | change management |
"""


def parse(block: str, category: str) -> list[dict]:
    out = []
    for line in block.strip().splitlines():
        parts = [p.strip() for p in line.split("|")]
        while len(parts) < 3:
            parts.append("")
        name, aliases, implies = parts[:3]
        out.append({
            "name": name,
            "category": category,
            "aliases": [a.strip() for a in aliases.split(",") if a.strip()],
            "implies": [i.strip() for i in implies.split(",") if i.strip()],
        })
    return out


def build() -> list[dict]:
    return (parse(TECHNICAL, "technical") + parse(BUSINESS, "technical") + parse(LANGUAGES, "language")
            + parse(SOFT, "soft") + parse(MANAGERIAL, "managerial"))


if __name__ == "__main__":
    data = build()
    names = {d["name"] for d in data}
    missing = {i for d in data for i in d["implies"] if i not in names}
    assert not missing, f"Compétences impliquées inconnues : {missing}"
    path = Path(__file__).with_name("skills.json")
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(data)} compétences écrites dans {path}")
