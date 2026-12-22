import re
from pypdf import PdfReader



SKILLS = [
    "Excel",
    "Advanced Excel",
    "SQL",
    "MySQL",
    "PostgreSQL",
    "Power BI",
    "Tableau",
    "Looker",
    "Python",
    "Pandas",
    "NumPy",
    "Matplotlib",
    "Seaborn",
    "Statistics",
    "Data Analysis",
    "Data Visualization",
    "Power Query",
    "Pivot Tables",
    "VLOOKUP",
    "XLOOKUP",
    "INDEX MATCH",
    "DAX",
    "ETL",
    "Data Cleaning",
    "Dashboard",
    "Reporting",

    "Joins",
    "Inner Join",
    "Left Join",
    "Right Join",
    "Full Join",
    "Subqueries",
    "CTE",
    "CTEs",
    "Window Functions",
    "Stored Procedures",
    "Triggers",
    "Views",
    "Indexes",
    "Database Design",
    "Database Administration",
    "Query Optimization",
    "Normalization",

    
    "Python Basics",
    "Data Structures",
    "Lists",
    "Tuples",
    "Dictionaries",
    "Functions",
    "Object Oriented Programming",
    "OOP",
    "File Handling",
    "Exception Handling",
    "Conditional Statements",
    "Loops",
    "Regular Expressions",

    "HTML",
    "CSS",
    "JavaScript",
    "React",
    "Node.js",
    "Flask",
    "Django",
    "Streamlit",
    "REST API",

    "Software Testing",
    "Manual Testing",
    "Automation Testing",
    "Selenium",
    "Test Cases",
    "Debugging",
    "Quality Assurance",

    
    "Machine Learning",
    "Artificial Intelligence",
    "Deep Learning",
    "Natural Language Processing",
    "NLP",
    "Scikit-learn",
    "TensorFlow",
    "PyTorch",

    "AWS",
    "Azure",
    "Google Cloud",
    "Docker",
    "Kubernetes",
    "Git",
    "GitHub",
    "Linux",
    "CI/CD",
    "DevOps",


    "Communication",
    "Problem Solving",
    "Analytical Thinking",
    "Teamwork",
    "Project Management",
    "Business Analysis",
    "Requirements Gathering",
    "Microsoft Office",
    "Word",
    "PowerPoint",
    "SAP",
    "ERP",
    "Agile",
    "Scrum"
]


ROLE_SKILLS = {
    "Data Analyst": [
        "SQL",
        "Excel",
        "Power BI",
        "Tableau",
        "Python",
        "Pandas",
        "Statistics",
        "Data Analysis",
        "Data Visualization"
    ],

    "SQL Developer": [
        "SQL",
        "MySQL",
        "PostgreSQL",
        "Joins",
        "Subqueries",
        "CTEs",
        "Window Functions",
        "Stored Procedures",
        "Triggers",
        "Indexes"
    ],

    "Python Developer": [
        "Python",
        "Functions",
        "Object Oriented Programming",
        "Data Structures",
        "Flask",
        "Django",
        "REST API",
        "Git",
        "GitHub"
    ],

    "Power BI Developer": [
        "Power BI",
        "DAX",
        "Power Query",
        "SQL",
        "Excel",
        "Data Modeling",
        "Data Visualization",
        "Dashboard"
    ],

    "Database Administrator": [
        "SQL",
        "MySQL",
        "PostgreSQL",
        "Database Administration",
        "Database Design",
        "Database Security",
        "Backup and Recovery",
        "Indexes",
        "Query Optimization"
    ],

    "Software Tester": [
        "Software Testing",
        "Manual Testing",
        "Automation Testing",
        "Selenium",
        "Test Cases",
        "SQL",
        "Python",
        "Debugging"
    ],

    "Web Developer": [
        "HTML",
        "CSS",
        "JavaScript",
        "React",
        "Node.js",
        "Python",
        "Flask",
        "Django",
        "Git",
        "GitHub"
    ],

    "Machine Learning Engineer": [
        "Python",
        "Machine Learning",
        "Artificial Intelligence",
        "Pandas",
        "NumPy",
        "Scikit-learn",
        "TensorFlow",
        "Statistics",
        "Deep Learning"
    ]
}

def extract_text_from_pdf(pdf_file):
    """
    Extract readable text from an uploaded PDF
    or a PDF file path.
    """

    reader = PdfReader(pdf_file)

    extracted_pages = []

    for page in reader.pages:
        page_text = page.extract_text()

        if page_text:
            extracted_pages.append(page_text)

    return "\n".join(extracted_pages)



def extract_skills(text):
    """
    Detect predefined skills in resume text
    or a job description.
    """

    if not text:
        return []

    text = str(text).lower()

    normalized_text = re.sub(r"[\s\-_/]+", " ", text)
    normalized_text = re.sub(r"\s+", " ", normalized_text)

    found_skills = []


    sorted_skills = sorted(
        SKILLS,
        key=len,
        reverse=True
    )

    for skill in sorted_skills:
        normalized_skill = re.sub(
            r"[\s\-_/]+",
            " ",
            skill.lower()
        ).strip()

        pattern = (
            r"(?<![a-z0-9])"
            + re.escape(normalized_skill)
            + r"(?![a-z0-9])"
        )

        if re.search(pattern, normalized_text):
            if skill not in found_skills:
                found_skills.append(skill)

    return found_skills



def recommend_roles(resume_skills):
    """
    Compare resume skills with required skills
    for each predefined role.
    """

    resume_skill_set = {
        str(skill).strip().lower()
        for skill in resume_skills
    }

    recommendations = []

    for role, required_skills in ROLE_SKILLS.items():

        matched_skills = [
            skill
            for skill in required_skills
            if skill.lower() in resume_skill_set
        ]

        missing_skills = [
            skill
            for skill in required_skills
            if skill.lower() not in resume_skill_set
        ]

        if required_skills:
            match_score = (
                len(matched_skills)
                / len(required_skills)
            ) * 100
        else:
            match_score = 0.0

        recommendations.append({
            "role": role,
            "match_score": round(match_score, 2),
            "matched_skills": matched_skills,
            "missing_skills": missing_skills
        })

    # Highest matching roles appear first
    recommendations.sort(
        key=lambda item: item["match_score"],
        reverse=True
    )

    return recommendations
          