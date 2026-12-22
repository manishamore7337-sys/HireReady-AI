import streamlit as st
import pandas as pd
import sqlite3
import json
import io
import re
import requests
from datetime import datetime
from urllib.parse import quote_plus

from resume_parser import (
    extract_text_from_pdf,
    extract_skills,
    recommend_roles
)


try:
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    )
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import inch
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False



st.set_page_config(
    page_title="HireReady AI",
    page_icon="💼",
    layout="wide"
)

st.title("💼 HireReady AI")
st.subheader("Smart Resume Analyzer & Career Preparation Platform")

st.write(
    "Analyze your resume, compare job descriptions, "
    "prepare for interviews, and track your job applications."
)



DB_NAME = "hireready.db"


def get_connection():
    return sqlite3.connect(DB_NAME)


def initialize_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS analysis_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at TEXT,
                resume_name TEXT,
                skills TEXT,
                recommended_roles TEXT,
                match_score REAL,
                job_description TEXT
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS job_applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company TEXT,
                role TEXT,
                job_link TEXT,
                applied_date TEXT,
                status TEXT,
                interview_date TEXT,
                notes TEXT,
                created_at TEXT
            )
        """)

        existing_columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(job_applications)"
            ).fetchall()
        }

        required_columns = {
            "company": "TEXT",
            "role": "TEXT",
            "job_link": "TEXT",
            "applied_date": "TEXT",
            "status": "TEXT",
            "interview_date": "TEXT",
            "notes": "TEXT",
            "created_at": "TEXT"
        }

        for column_name, column_type in required_columns.items():
            if column_name not in existing_columns:
                conn.execute(
                    f"ALTER TABLE job_applications "
                    f"ADD COLUMN {column_name} {column_type}"
                )

        conn.execute("""
            CREATE TABLE IF NOT EXISTS job_applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                company TEXT NOT NULL,
                role TEXT NOT NULL,
                job_link TEXT,
                applied_date TEXT,
                status TEXT,
                interview_date TEXT,
                notes TEXT,
                created_at TEXT
            )
        """)


initialize_database()



def safe_list(value):
    """Convert a value into a list safely."""
    if value is None:
        return []

    if isinstance(value, list):
        return value

    if isinstance(value, tuple):
        return list(value)

    return [value]


def get_role_name(item):
    if isinstance(item, dict):
        return (
            item.get("role")
            or item.get("job_role")
            or item.get("title")
            or "Recommended Role"
        )
    return str(item)


def get_role_score(item):
    if isinstance(item, dict):
        score = (
            item.get("match_score")
            or item.get("match_percentage")
            or item.get("score")
            or 0
        )
        try:
            return float(score)
        except (ValueError, TypeError):
            return 0.0
    return 0.0


def get_role_skills(item, key):
    if isinstance(item, dict):
        return safe_list(
            item.get(key)
            or item.get("matching_skills" if key == "matched_skills"
                         else "skills_to_learn")
            or []
        )
    return []


def make_job_search_url(role, platform):
    query = quote_plus(role)

    if platform == "LinkedIn":
        return f"https://www.linkedin.com/jobs/search/?keywords={query}"

    return f"https://www.indeed.com/jobs?q={query}"


def create_pdf_report(
    resume_name,
    skills,
    recommendations,
    job_match_score=None,
    matched_job_skills=None,
    missing_job_skills=None
):
    """Create a downloadable PDF analysis report."""

    if not PDF_AVAILABLE:
        return None

    buffer = io.BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40
    )

    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph("HireReady AI - Resume Analysis Report", styles["Title"]))
    story.append(Spacer(1, 12))
    story.append(Paragraph(f"Resume: {resume_name}", styles["Normal"]))
    story.append(
        Paragraph(
            f"Generated: {datetime.now().strftime('%d-%m-%Y %H:%M')}",
            styles["Normal"]
        )
    )
    story.append(Spacer(1, 15))

    story.append(Paragraph("1. Skills Found", styles["Heading2"]))
    story.append(
        Paragraph(
            ", ".join(map(str, skills)) if skills else "No predefined skills detected.",
            styles["BodyText"]
        )
    )
    story.append(Spacer(1, 12))

    if job_match_score is not None:
        story.append(Paragraph("2. Job Description Match", styles["Heading2"]))
        story.append(
            Paragraph(
                f"Keyword skill match: {job_match_score:.1f}%",
                styles["BodyText"]
            )
        )
        story.append(
            Paragraph(
                "Matching skills: " + (
                    ", ".join(map(str, matched_job_skills))
                    if matched_job_skills else "None detected"
                ),
                styles["BodyText"]
            )
        )
        story.append(
            Paragraph(
                "Missing skills: " + (
                    ", ".join(map(str, missing_job_skills))
                    if missing_job_skills else "None detected"
                ),
                styles["BodyText"]
            )
        )
        story.append(Spacer(1, 12))

    story.append(Paragraph("3. Recommended Roles", styles["Heading2"]))

    rows = [["Job Role", "Match %", "Matching Skills", "Skills to Learn"]]

    for item in recommendations:
        rows.append([
            str(get_role_name(item)),
            f"{get_role_score(item):.1f}%",
            ", ".join(map(str, get_role_skills(item, "matched_skills"))) or "-",
            ", ".join(map(str, get_role_skills(item, "missing_skills"))) or "-"
        ])

    if len(rows) == 1:
        rows.append(["No recommendations", "-", "-", "-"])

    table = Table(rows, repeatRows=1, colWidths=[105, 55, 145, 145])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#243447")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("FONTSIZE", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 6)
    ]))

    story.append(table)
    story.append(Spacer(1, 15))
    story.append(
        Paragraph(
            "Note: Scores are based on detected skills and predefined rules. "
            "They are not a guarantee of selection or employment.",
            styles["Italic"]
        )
    )

    document.build(story)
    buffer.seek(0)
    return buffer.getvalue()


page = st.sidebar.radio(
    "Navigate",
    [
        "🏠 Resume Analyzer",
        "🎯 Interview Preparation",
        "📚 Learning Roadmap",
        "📊 Recruitment Analytics",
        "📌 Job Application Tracker",
        "🕘 Saved History",
        "🌐 Live Job Search"
    ]
)



if page == "🏠 Resume Analyzer":

    st.header("📄 Resume Analyzer")

    uploaded_file = st.file_uploader(
        "Upload your resume in PDF format",
        type=["pdf"]
    )

    job_description = st.text_area(
        "Paste the Job Description (optional)",
        placeholder="Paste the job responsibilities and required skills here...",
        height=180
    )

    analyze_button = st.button(
        "🔍 Analyze My Resume",
        type="primary"
    )

    if analyze_button:

        if uploaded_file is None:
            st.warning("Please upload your resume PDF first.")

        else:
            try:
                with st.spinner("Analyzing your resume..."):

                    uploaded_file.seek(0)
                    resume_text = extract_text_from_pdf(uploaded_file)
                    uploaded_file.seek(0)

                    if not resume_text or not str(resume_text).strip():
                        st.error(
                            "No readable text found. Please upload a text-based PDF."
                        )
                        st.stop()

                    resume_skills = safe_list(extract_skills(resume_text))
                    recommendations = safe_list(
                        recommend_roles(resume_skills)
                    )

                    # Job description matching
                    jd_skills = []
                    matched_jd_skills = []
                    missing_jd_skills = []
                    jd_match_score = None

                    if job_description.strip():
                        jd_skills = safe_list(
                            extract_skills(job_description)
                        )

                        resume_skill_set = {
                            str(skill).strip().lower()
                            for skill in resume_skills
                        }

                        jd_skill_map = {
                            str(skill).strip().lower(): str(skill).strip()
                            for skill in jd_skills
                        }

                        matched_jd_skills = [
                            skill for skill in jd_skill_map
                            if skill in resume_skill_set
                        ]

                        missing_jd_skills = [
                            skill for skill in jd_skill_map
                            if skill not in resume_skill_set
                        ]

                        if jd_skill_map:
                            jd_match_score = (
                                len(matched_jd_skills)
                                / len(jd_skill_map)
                            ) * 100
                        else:
                            jd_match_score = 0.0

                    result = {
                        "resume_name": uploaded_file.name,
                        "skills": resume_skills,
                        "recommendations": recommendations,
                        "job_description": job_description,
                        "jd_skills": jd_skills,
                        "matched_jd_skills": matched_jd_skills,
                        "missing_jd_skills": missing_jd_skills,
                        "jd_match_score": jd_match_score,
                        "resume_text": resume_text
                    }

                    st.session_state["analysis_result"] = result

                    with get_connection() as conn:
                        conn.execute("""
                            INSERT INTO analysis_history
                            (created_at, resume_name, skills,
                             recommended_roles, match_score, job_description)
                            VALUES (?, ?, ?, ?, ?, ?)
                        """, (
                            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            uploaded_file.name,
                            json.dumps(resume_skills),
                            json.dumps([
                                {
                                    "role": get_role_name(item),
                                    "score": get_role_score(item)
                                }
                                for item in recommendations
                            ]),
                            jd_match_score,
                            job_description
                        ))

                st.success("Resume analysis completed!")

            except Exception as error:
                st.error(f"Analysis failed: {error}")
                st.info(
                    "Check that resume_parser.py contains the required "
                    "functions and that the uploaded PDF is readable."
                )

    result = st.session_state.get("analysis_result")

    if result:
        st.divider()
        st.subheader("📌 Analysis Results")

        st.caption(f"Resume: {result['resume_name']}")

        skills = result["skills"]
        recommendations = result["recommendations"]

        col1, col2, col3 = st.columns(3)

        with col1:
            st.metric("Skills Found", len(skills))

        with col2:
            st.metric("Recommended Roles", len(recommendations))

        with col3:
            score = result["jd_match_score"]
            st.metric(
                "Job Description Match",
                f"{score:.1f}%" if score is not None else "Not provided"
            )

        st.subheader("🛠️ Skills Found")
        if skills:
            st.write(", ".join(map(str, skills)))
        else:
            st.info("No skills from the current skill list were detected.")

        if result["job_description"].strip():
            st.subheader("🎯 Job Description Matching")

            if result["jd_skills"]:
                st.progress(
                    min(max(result["jd_match_score"] / 100, 0), 1)
                )

                st.write(
                    f"**Keyword skill match: {result['jd_match_score']:.1f}%**"
                )

                st.write(
                    "**Matching skills:**",
                    ", ".join(result["matched_jd_skills"]) or "None detected"
                )

                st.write(
                    "**Skills to learn:**",
                    ", ".join(result["missing_jd_skills"]) or "None detected"
                )
            else:
                st.warning(
                    "No recognized skills were found in the job description. "
                    "The matching percentage is not meaningful for this description."
                )

        st.subheader("💼 Recommended Job Roles")

        if recommendations:
            for item in recommendations:
                role_name = get_role_name(item)
                score = get_role_score(item)
                matching = get_role_skills(item, "matched_skills")
                missing = get_role_skills(item, "missing_skills")

                with st.expander(f"{role_name} — {score:.1f}% skill match"):
                    st.write(
                        "**Matching skills:**",
                        ", ".join(map(str, matching)) or "Not available"
                    )
                    st.write(
                        "**Skills to learn:**",
                        ", ".join(map(str, missing)) or "Not available"
                    )

                    st.markdown(
                        f"[Search jobs on LinkedIn]({make_job_search_url(role_name, 'LinkedIn')})"
                    )
                    st.markdown(
                        f"[Search jobs on Indeed]({make_job_search_url(role_name, 'Indeed')})"
                    )
        else:
            st.info("No job-role recommendations were returned.")

        st.subheader("📥 Download Report")

        if PDF_AVAILABLE:
            try:
                pdf_data = create_pdf_report(
                    result["resume_name"],
                    result["skills"],
                    result["recommendations"],
                    result["jd_match_score"],
                    result["matched_jd_skills"],
                    result["missing_jd_skills"]
                )

                if pdf_data:
                    st.download_button(
                        "Download Resume Analysis PDF",
                        data=pdf_data,
                        file_name="HireReady_AI_Report.pdf",
                        mime="application/pdf"
                    )
            except Exception as error:
                st.error(f"Could not create the PDF report: {error}")
        else:
            st.warning(
                "PDF report needs ReportLab. Run: pip install reportlab"
            )

        st.caption(
            "Matching is based on predefined skill keywords. "
            "It does not predict actual hiring decisions."
        )


elif page == "🎯 Interview Preparation":

    st.header("🎯 Interview Preparation")

    role_options = [
        "Data Analyst",
        "SQL Developer",
        "Python Developer",
        "Power BI Developer",
        "Database Administrator",
        "Software Tester",
        "Web Developer"
    ]

    selected_role = st.selectbox(
        "Choose your target job role",
        role_options
    )

    interview_questions = {
        "Data Analyst": [
            ("What does a Data Analyst do?",
             "A Data Analyst cleans, analyzes, and visualizes data to help businesses make decisions."),
            ("What is data cleaning?",
             "Data cleaning means fixing missing, duplicate, incorrect, or inconsistent data."),
            ("What is a Pivot Table?",
             "A Pivot Table summarizes and analyzes data in Excel."),
            ("What is SQL used for?",
             "SQL is used to store, retrieve, and manage data in relational databases."),
            ("What is Power BI?",
             "Power BI is a tool used to create interactive reports and dashboards.")
        ],
        "SQL Developer": [
            ("What is SQL?",
             "SQL is a language used to work with relational databases."),
            ("What is a primary key?",
             "A primary key uniquely identifies each row in a table."),
            ("What is a JOIN?",
             "A JOIN combines related data from two or more tables."),
            ("What is the difference between WHERE and HAVING?",
             "WHERE filters rows before grouping; HAVING filters groups after grouping."),
            ("What is a GROUP BY clause?",
             "GROUP BY groups rows that share the same values.")
        ],
        "Python Developer": [
            ("What is Python?",
             "Python is a high-level programming language."),
            ("What is a list?",
             "A list is an ordered and changeable collection of items."),
            ("What is a dictionary?",
             "A dictionary stores data as key-value pairs."),
            ("What is a function?",
             "A function is a reusable block of code."),
            ("What is a loop?",
             "A loop repeats a block of code.")
        ],
        "Power BI Developer": [
            ("What is Power BI?",
             "Power BI is a business intelligence and visualization tool."),
            ("What is DAX?",
             "DAX is a formula language used for calculations in Power BI."),
            ("What is Power Query?",
             "Power Query helps connect, clean, and transform data."),
            ("What is a slicer?",
             "A slicer is a visual filter used in a report."),
            ("What is a relationship?",
             "A relationship connects tables through related columns.")
        ],
        "Database Administrator": [
            ("What does a DBA do?",
             "A DBA manages database availability, security, backups, and performance."),
            ("What is a database backup?",
             "A backup is a copy of data that can help restore it after data loss."),
            ("What is an index?",
             "An index can help a database find records faster."),
            ("What is database security?",
             "Database security protects data from unauthorized access."),
            ("What is normalization?",
             "Normalization organizes tables to reduce unnecessary duplication.")
        ],
        "Software Tester": [
            ("What is software testing?",
             "Software testing checks whether an application works as expected."),
            ("What is a bug?",
             "A bug is an error or defect in software."),
            ("What is manual testing?",
             "Manual testing means a person tests software without test automation."),
            ("What is regression testing?",
             "Regression testing checks whether changes have broken existing features."),
            ("What is a test case?",
             "A test case contains steps and expected results for checking a feature.")
        ],
        "Web Developer": [
            ("What is HTML?",
             "HTML defines the structure of a web page."),
            ("What is CSS?",
             "CSS controls the appearance and layout of a web page."),
            ("What is JavaScript?",
             "JavaScript adds interactive behavior to web pages."),
            ("What is a frontend?",
             "The frontend is the part of a website users see and interact with."),
            ("What is a backend?",
             "The backend handles server-side logic and data processing.")
        ]
    }

    questions = interview_questions[selected_role]

    st.subheader(f"Practice Questions: {selected_role}")

    for number, (question, answer) in enumerate(questions, start=1):
        with st.expander(f"Q{number}. {question}"):
            st.write("**Sample answer:**")
            st.write(answer)

    st.divider()
    st.subheader("📝 Quick Interview Quiz")

    quiz_questions = {
        "Data Analyst": {
            "What is mainly used to summarize data in Excel?": [
                "Paint",
                "Pivot Table",
                "Notepad",
                "Calculator"
            ],
            "Which language is used to query relational databases?": [
                "HTML",
                "CSS",
                "SQL",
                "Photoshop"
            ]
        },
        "SQL Developer": {
            "Which key uniquely identifies a row?": [
                "Foreign key",
                "Primary key",
                "Duplicate key",
                "Sort key"
            ],
            "Which clause filters rows?": [
                "WHERE",
                "ORDER BY",
                "SELECT",
                "CREATE"
            ]
        },
        "Python Developer": {
            "Which symbol starts a Python comment?": [
                "//",
                "#",
                "<!--",
                "**"
            ],
            "Which data type is an ordered, changeable collection?": [
                "List",
                "Integer",
                "Boolean",
                "Float"
            ]
        },
        "Power BI Developer": {
            "Which language is used for Power BI calculations?": [
                "DAX",
                "HTML",
                "CSS",
                "XML"
            ],
            "Which feature filters report visuals interactively?": [
                "Slicer",
                "Text editor",
                "File explorer",
                "Paint"
            ]
        },
        "Database Administrator": {
            "What helps speed up database searches?": [
                "Index",
                "Wallpaper",
                "Font",
                "Slide"
            ],
            "What is used to recover data after loss?": [
                "Backup",
                "Chart",
                "Filter",
                "Theme"
            ]
        },
        "Software Tester": {
            "What is a defect in software commonly called?": [
                "Bug",
                "Feature",
                "Folder",
                "Table"
            ],
            "What checks that existing functionality still works after a change?": [
                "Regression testing",
                "Formatting",
                "Printing",
                "Sorting"
            ]
        },
        "Web Developer": {
            "Which technology structures a web page?": [
                "HTML",
                "SQL",
                "Excel",
                "Power BI"
            ],
            "Which technology styles a web page?": [
                "CSS",
                "MySQL",
                "Python list",
                "Power Query"
            ]
        }
    }

    correct_answers = {
        "Data Analyst": {
            "What is mainly used to summarize data in Excel?": "Pivot Table",
            "Which language is used to query relational databases?": "SQL"
        },
        "SQL Developer": {
            "Which key uniquely identifies a row?": "Primary key",
            "Which clause filters rows?": "WHERE"
        },
        "Python Developer": {
            "Which symbol starts a Python comment?": "#",
            "Which data type is an ordered, changeable collection?": "List"
        },
        "Power BI Developer": {
            "Which language is used for Power BI calculations?": "DAX",
            "Which feature filters report visuals interactively?": "Slicer"
        },
        "Database Administrator": {
            "What helps speed up database searches?": "Index",
            "What is used to recover data after loss?": "Backup"
        },
        "Software Tester": {
            "What is a defect in software commonly called?": "Bug",
            "What checks that existing functionality still works after a change?": "Regression testing"
        },
        "Web Developer": {
            "Which technology structures a web page?": "HTML",
            "Which technology styles a web page?": "CSS"
        }
    }

    quiz = quiz_questions[selected_role]
    user_answers = {}

    with st.form("interview_quiz_form"):
        for question, options in quiz.items():
            user_answers[question] = st.radio(
                question,
                options,
                key=f"{selected_role}_{question}"
            )

        submitted = st.form_submit_button("Check My Answers")

    if submitted:
        correct = correct_answers[selected_role]
        score = sum(
            1 for question, answer in user_answers.items()
            if answer == correct[question]
        )

        st.success(f"Your score: {score}/{len(quiz)}")

        if score == len(quiz):
            st.write("Excellent! All answers are correct.")
        else:
            st.write("Review the sample answers and try again.")

        for question, answer in user_answers.items():
            if answer != correct[question]:
                st.write(f"**{question}** — Correct answer: {correct[question]}")


elif page == "📚 Learning Roadmap":

    st.header("📚 Personalized Learning Roadmap")
    st.write("Choose a target role and select the skills you already know.")

    roadmap_roles = {
        "Data Analyst": [
            "Excel", "SQL", "Power BI", "Python",
            "Pandas", "Statistics", "Data Visualization"
        ],
        "SQL Developer": [
            "SQL", "Joins", "Subqueries", "CTEs",
            "Window Functions", "Stored Procedures", "Indexes"
        ],
        "Python Developer": [
            "Python Basics", "Conditions", "Loops",
            "Lists", "Dictionaries", "Functions", "OOP"
        ],
        "Power BI Developer": [
            "Power BI", "Power Query", "Data Modeling",
            "DAX", "Relationships", "Dashboards", "SQL"
        ],
        "Database Administrator": [
            "SQL", "Database Design", "Indexes",
            "Backup and Recovery", "Security", "Performance Tuning"
        ]
    }

    roadmap_role = st.selectbox(
        "Select your target role",
        list(roadmap_roles.keys())
    )

    known_skills = st.multiselect(
        "Select skills you already know",
        roadmap_roles[roadmap_role]
    )

    if st.button("Generate My Learning Roadmap"):
        missing_skills = [
            skill for skill in roadmap_roles[roadmap_role]
            if skill not in known_skills
        ]

        st.subheader(f"Your Roadmap: {roadmap_role}")

        if not missing_skills:
            st.success("You selected all skills in this roadmap. Build projects and practice interviews next.")
        else:
            for week, skill in enumerate(missing_skills, start=1):
                st.markdown(f"**Week {week}: {skill}**")
                st.write(
                    f"Learn {skill}, practice basic exercises, "
                    "and create a small task or project."
                )

        st.info(
            "This is a rule-based learning plan. Adjust the pace to your schedule."
        )


elif page == "📊 Recruitment Analytics":

    st.header("📊 Recruitment Analytics Dashboard")

    with get_connection() as conn:
        history_df = pd.read_sql_query(
            "SELECT * FROM analysis_history ORDER BY id DESC",
            conn
        )

    total_resumes = len(history_df)

    if total_resumes > 0:
        all_skills = []

        for skill_text in history_df["skills"].dropna():
            try:
                all_skills.extend(json.loads(skill_text))
            except (json.JSONDecodeError, TypeError):
                pass

        skill_counts = pd.Series(
            [str(skill) for skill in all_skills]
        ).value_counts()

        role_counts = {}

        for roles_text in history_df["recommended_roles"].dropna():
            try:
                roles = json.loads(roles_text)
                for role in roles:
                    name = role.get("role", "Unknown")
                    role_counts[name] = role_counts.get(name, 0) + 1
            except (json.JSONDecodeError, TypeError):
                pass

        scores = pd.to_numeric(
            history_df["match_score"], errors="coerce"
        ).dropna()

        average_score = float(scores.mean()) if not scores.empty else 0

        col1, col2, col3 = st.columns(3)

        col1.metric("Resumes Analyzed", total_resumes)
        col2.metric(
            "Average JD Match",
            f"{average_score:.1f}%" if not scores.empty else "N/A"
        )
        col3.metric("Unique Skills Found", len(set(all_skills)))

        left, right = st.columns(2)

        with left:
            st.subheader("Common Resume Skills")
            if not skill_counts.empty:
                st.bar_chart(skill_counts.head(10))
            else:
                st.info("No skill data available yet.")

        with right:
            st.subheader("Recommended Role Distribution")
            if role_counts:
                role_df = pd.DataFrame(
                    list(role_counts.items()),
                    columns=["Role", "Count"]
                ).set_index("Role")
                st.bar_chart(role_df)
            else:
                st.info("No role recommendations available yet.")

        st.subheader("Recent Resume Analysis Records")
        display_df = history_df[
            ["created_at", "resume_name", "match_score"]
        ].copy()
        display_df["match_score"] = display_df["match_score"].apply(
            lambda x: f"{x:.1f}%" if pd.notna(x) else "Not provided"
        )
        st.dataframe(display_df, use_container_width=True)

        csv_data = history_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            "Download Analytics Data (CSV)",
            data=csv_data,
            file_name="hireready_analytics.csv",
            mime="text/csv"
        )

    else:
        st.info(
            "No analysis history yet. Analyze a resume first to populate this dashboard."
        )


elif page == "📌 Job Application Tracker":

    st.header("📌 Job Application Tracker")
    st.write("Record applications and update their status.")

    with st.form("add_job_form"):
        company = st.text_input("Company Name")
        role = st.text_input("Job Role")
        job_link = st.text_input("Job Link (optional)")
        applied_date = st.date_input("Application Date")
        status = st.selectbox(
            "Application Status",
            [
                "Interested",
                "Applied",
                "Assessment",
                "Interview",
                "Selected",
                "Rejected",
                "No Response"
            ]
        )
        interview_date = st.date_input(
            "Interview Date (optional)",
            value=None
        )
        notes = st.text_area("Notes (optional)")

        add_job = st.form_submit_button("Save Application")

    if add_job:
        if not company.strip() or not role.strip():
            st.error("Please enter both company name and job role.")
        else:
           with get_connection() as conn:
                existing_columns = {
                    row[1] for row in conn.execute(
                        "PRAGMA table_info(job_applications)"
                    ).fetchall()
                }

                columns_to_save = {
                    "company": company.strip(),
                    "role": role.strip(),
                    "job_role": role.strip(),
                    "job_link": job_link.strip(),
                    "applied_date": str(applied_date),
                    "status": status,
                    "interview_date": str(interview_date) if interview_date else "",
                    "notes": notes.strip(),
                    "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                }

                save_columns = [
                    name for name in columns_to_save
                    if name in existing_columns
                ]

                names = ", ".join(save_columns)
                marks = ", ".join(["?"] * len(save_columns))
                values = [columns_to_save[name] for name in save_columns]

                conn.execute(
                    f"INSERT INTO job_applications ({names}) VALUES ({marks})",
                    values
                )
                st.success("Job application saved!")

    st.divider()
    st.subheader("Your Applications")

    with get_connection() as conn:
        applications_df = pd.read_sql_query(
            "SELECT * FROM job_applications ORDER BY id DESC",
            conn
        )

    if not applications_df.empty:
        c1, c2, c3 = st.columns(3)

        c1.metric("Total Applications", len(applications_df))
        c2.metric(
            "Interviews",
            int((applications_df["status"] == "Interview").sum())
        )
        c3.metric(
            "Selected",
            int((applications_df["status"] == "Selected").sum())
        )

        st.dataframe(
            applications_df.drop(columns=["id"]),
            use_container_width=True
        )

        application_ids = applications_df["id"].tolist()

        selected_id = st.selectbox(
            "Choose an application to update",
            application_ids,
            format_func=lambda x: (
                f"#{x} — "
                f"{applications_df.loc[applications_df['id'] == x, 'company'].iloc[0]} / "
                f"{applications_df.loc[applications_df['id'] == x, 'role'].iloc[0]}"
            )
        )

        new_status = st.selectbox(
            "New status",
            [
                "Interested",
                "Applied",
                "Assessment",
                "Interview",
                "Selected",
                "Rejected",
                "No Response"
            ],
            key="update_job_status"
        )

        if st.button("Update Application Status"):
            with get_connection() as conn:
                conn.execute(
                    "UPDATE job_applications SET status = ? WHERE id = ?",
                    (new_status, selected_id)
                )
            st.success("Status updated.")
            st.rerun()

        if st.button("Delete Selected Application"):
            with get_connection() as conn:
                conn.execute(
                    "DELETE FROM job_applications WHERE id = ?",
                    (selected_id,)
                )
            st.success("Application deleted.")
            st.rerun()

        st.download_button(
            "Download Applications (CSV)",
            data=applications_df.to_csv(index=False).encode("utf-8"),
            file_name="job_applications.csv",
            mime="text/csv"
        )

    else:
        st.info("No applications saved yet. Add your first application above.")


elif page == "🕘 Saved History":

    st.header("🕘 Saved Resume Analysis History")

    with get_connection() as conn:
        history_df = pd.read_sql_query(
            "SELECT * FROM analysis_history ORDER BY id DESC",
            conn
        )

    if history_df.empty:
        st.info("No saved analysis history yet.")
    else:
        st.dataframe(
            history_df[
                [
                    "id",
                    "created_at",
                    "resume_name",
                    "match_score"
                ]
            ],
            use_container_width=True
        )

        record_id = st.selectbox(
            "Choose a saved analysis to view",
            history_df["id"].tolist()
        )

        selected_record = history_df[
            history_df["id"] == record_id
        ].iloc[0]

        st.subheader(selected_record["resume_name"])

        try:
            saved_skills = json.loads(selected_record["skills"])
            st.write("**Detected skills:**", ", ".join(saved_skills))
        except (json.JSONDecodeError, TypeError):
            st.write("Saved skills could not be read.")

        try:
            saved_roles = json.loads(selected_record["recommended_roles"])
            st.write("**Recommended roles:**")
            st.dataframe(pd.DataFrame(saved_roles), use_container_width=True)
        except (json.JSONDecodeError, TypeError):
            st.write("Saved role details could not be read.")

        if st.button("Delete Selected History Record"):
            with get_connection() as conn:
                conn.execute(
                    "DELETE FROM analysis_history WHERE id = ?",
                    (int(record_id),)
                )
            st.success("History record deleted.")
            st.rerun()

            
elif page == "🌐 Live Job Search":

    st.header("🌐 Live Job Search")
    st.write("Find entry-level remote jobs available in India.")

    role = st.selectbox(
        "Choose a job role",
        [
            "Data Analyst",
            "SQL Developer",
            "Excel",
            "Power BI",
            "Python Developer"
        ]
    )

    job_type = st.selectbox(
        "Employment type",
        ["All", "Full Time", "Intern"]
    )

    if st.button("🔍 Search Jobs"):

        params = {
            "q": role,
            "country": "IN",
            "seniority": "Entry-level",
            "sort": "recent",
            "page": 1
        }

        if job_type != "All":
            params["employment_type"] = job_type

        try:
            response = requests.get(
                "https://himalayas.app/jobs/api/search",
                params=params,
                timeout=20
            )
            response.raise_for_status()

            result = response.json()
            jobs = result.get("jobs", [])
            total_jobs = result.get("totalCount", len(jobs))
            offset = result.get("offset", 0)

            st.metric("Total Jobs Found", total_jobs)

            if not jobs:
                st.warning(
                    "No jobs found. Try another role or employment type."
                )
            else:
                st.caption(
                    f"Showing {offset + 1}–{offset + len(jobs)} "
                    f"of {total_jobs} jobs"
                )

                for job in jobs:
                    with st.container(border=True):
                        st.subheader(
                            job.get("title", "Job title unavailable")
                        )

                        st.write(
                            "**Company:**",
                            job.get("companyName", "Not specified")
                        )
                        st.write(
                            "**Employment Type:**",
                            job.get("employmentType", "Not specified")
                        )
                        st.write(
                            "**Experience:**",
                            ", ".join(job.get("seniority") or [])
                            or "Not specified"
                        )
                        st.write(
                            "**Location:**",
                            ", ".join(
                                job.get("locationRestrictions") or []
                            ) or "Check job listing"
                        )

                        minimum = job.get("minSalary")
                        maximum = job.get("maxSalary")
                        currency = job.get("currency") or ""

                        if minimum is not None or maximum is not None:
                            st.write(
                                f"**Salary:** "
                                f"{minimum if minimum is not None else 'Not specified'}"
                                f" – "
                                f"{maximum if maximum is not None else 'Not specified'} "
                                f"{currency} "
                                f"({job.get('salaryPeriod', 'period not specified')})"
                            )
                        else:
                            st.write("**Salary:** Not specified")

                        description = str(
                            job.get("excerpt")
                            or job.get("description")
                            or ""
                        )
                        if description:
                            description = re.sub(
                                r"<[^>]+>", " ", description
                            )
                            description = re.sub(
                                r"\s+", " ", description
                            ).strip()
                            st.write(description[:350])

                        link = job.get("applicationLink", "")
                        if link.startswith("https://"):
                            st.link_button("Apply for Job ↗", link)

                        st.caption("Source: Himalayas")

        except requests.RequestException as error:
            st.error(f"Could not load jobs: {error}")

        except (ValueError, TypeError, AttributeError) as error:
            st.error(f"Could not read job results: {error}")

st.divider()
st.caption(
    "HireReady AI | Portfolio project | "
    "Resume matching is based on predefined keywords and is not a hiring guarantee."
)