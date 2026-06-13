#!/usr/bin/env python3
"""
Generate Complete Academic Final Report for Competitive Intelligence Platform
Following IUB Project Report Structure
"""

try:
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement
except ImportError:
    print("Installing required packages...")
    import subprocess
    import sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "python-docx", "Pillow", "-q"])
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
    from docx.oxml.ns import qn
    from docx.oxml import OxmlElement

import os
from datetime import datetime

# Screenshot paths
screenshots = {
    'dashboard': r'C:\Users\Malik\Pictures\Screenshots\dashboard.png',
    'projects': r'C:\Users\Malik\Pictures\Screenshots\projects.png',
    'analysis': r'C:\Users\Malik\Pictures\Screenshots\analysis.png',
    'settings': r'C:\Users\Malik\Pictures\Screenshots\settings.png',
    'strategy': r'C:\Users\Malik\Pictures\Screenshots\strategy chat and notes.png',
}

def add_page_break(doc):
    """Add a page break"""
    doc.add_page_break()

def add_heading_custom(doc, text, level=1, alignment=WD_ALIGN_PARAGRAPH.LEFT):
    """Add a formatted heading"""
    heading = doc.add_heading(text, level=level)
    heading.alignment = alignment
    return heading

def add_paragraph_custom(doc, text='', bold=False, italic=False, font_size=11, alignment=WD_ALIGN_PARAGRAPH.LEFT):
    """Add a formatted paragraph"""
    para = doc.add_paragraph()
    if text:
        run = para.add_run(text)
        run.font.size = Pt(font_size)
        run.font.name = 'Calibri'
        if bold:
            run.bold = True
        if italic:
            run.italic = True
    para.alignment = alignment
    return para

def add_image_with_caption(doc, img_path, caption, width_inches=6):
    """Add image with caption"""
    if os.path.exists(img_path):
        try:
            doc.add_picture(img_path, width=Inches(width_inches))
            last_paragraph = doc.paragraphs[-1]
            last_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            
            # Add caption
            caption_para = doc.add_paragraph()
            caption_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            caption_run = caption_para.add_run(caption)
            caption_run.font.size = Pt(10)
            caption_run.italic = True
            return True
        except Exception as e:
            add_paragraph_custom(doc, f"[Image not available: {caption}]", italic=True)
            return False
    else:
        add_paragraph_custom(doc, f"[Image not found: {caption}]", italic=True)
        return False

def add_table(doc, data, headers=None):
    """Add a table to document"""
    rows = len(data) + (1 if headers else 0)
    cols = len(data[0]) if data else 0
    
    table = doc.add_table(rows=rows, cols=cols)
    table.style = 'Light Grid Accent 1'
    
    if headers:
        for i, header in enumerate(headers):
            cell = table.rows[0].cells[i]
            cell.text = header
            for paragraph in cell.paragraphs:
                for run in paragraph.runs:
                    run.font.bold = True
    
    start_row = 1 if headers else 0
    for i, row_data in enumerate(data):
        for j, cell_data in enumerate(row_data):
            table.rows[start_row + i].cells[j].text = str(cell_data)
    
    return table

def create_title_page(doc):
    """Create title page"""
    # University name
    para = add_paragraph_custom(doc, 'The Islamia University of Bahawalpur', font_size=16, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    para.runs[0].bold = True
    doc.add_paragraph()
    doc.add_paragraph()
    doc.add_paragraph()
    
    # Project title
    title_para = add_paragraph_custom(doc, 'IntelEdge AI: Competitive Intelligence Platform', font_size=18, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    title_para.runs[0].bold = True
    doc.add_paragraph()
    doc.add_paragraph()
    
    # Subtitle
    add_paragraph_custom(doc, 'AI-Powered Multi-User Strategic Analysis System', font_size=14, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_paragraph()
    doc.add_paragraph()
    doc.add_paragraph()
    
    # Presentation info
    add_paragraph_custom(doc, 'A project presented to', font_size=12, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    add_paragraph_custom(doc, 'Department of Artificial Intelligence, IUB Bahawalpur', font_size=12, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_paragraph()
    doc.add_paragraph()
    
    # Degree info
    add_paragraph_custom(doc, 'In partial fulfillment', font_size=12, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    add_paragraph_custom(doc, 'of the requirement for the degree of', font_size=12, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_paragraph()
    doc.add_paragraph()
    
    para = add_paragraph_custom(doc, 'Bachelor of Science in Artificial Intelligence (2022-2026)', font_size=12, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    para.runs[0].bold = True
    doc.add_paragraph()
    doc.add_paragraph()
    doc.add_paragraph()
    
    # Student info placeholder
    add_paragraph_custom(doc, 'By', font_size=12, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_paragraph()
    
    # Table for student info
    data = [['Student Name', 'Roll No', 'Session']]
    add_table(doc, [], headers=['Student Name', 'Roll No', 'Session'])
    
    add_page_break(doc)

def create_declaration(doc):
    """Create declaration page"""
    add_heading_custom(doc, 'DECLARATION', level=1, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_paragraph()
    
    declaration_text = (
        "We hereby declare that this software, neither whole nor as a part has been copied out from any source. "
        "It is further declared that we have developed this software and accompanied report entirely on the basis "
        "of our personal efforts. If any part of this project is proved to be copied out from any source or found "
        "to be reproduction of some other. We will stand by the consequences. No Portion of the work presented has "
        "been submitted of any application for any other degree or qualification of this or any other university or "
        "institute of learning."
    )
    add_paragraph_custom(doc, declaration_text, font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_paragraph()
    doc.add_paragraph()
    doc.add_paragraph()
    
    add_paragraph_custom(doc, 'Student Name', font_size=11)
    add_paragraph_custom(doc, '_' * 30, font_size=11)
    
    add_page_break(doc)

def create_certificate(doc):
    """Create certificate of approval"""
    add_heading_custom(doc, 'CERTIFICATE OF APPROVAL', level=1, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_paragraph()
    
    cert_text = (
        'It is to certify that the final year project titled "IntelEdge AI: Competitive Intelligence Platform" '
        'was developed as partial fulfillment for the BS (AI) degree.\n\n'
        'The project implementation, evaluation, and final report preparation were completed by the student under '
        'the supervision of the assigned faculty supervisor and are considered adequate in scope and quality for BS (AI).'
    )
    add_paragraph_custom(doc, cert_text, font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_paragraph()
    doc.add_paragraph()
    
    add_paragraph_custom(doc, 'Supervisor', font_size=11)
    add_paragraph_custom(doc, '_' * 40, font_size=11)
    doc.add_paragraph()
    doc.add_paragraph()
    
    add_paragraph_custom(doc, 'External Examiner', font_size=11)
    add_paragraph_custom(doc, '_' * 40, font_size=11)
    doc.add_paragraph()
    doc.add_paragraph()
    
    add_paragraph_custom(doc, 'Chairman Department of Artificial Intelligence', font_size=11)
    add_paragraph_custom(doc, '_' * 40, font_size=11)
    
    add_page_break(doc)

def create_acknowledgement(doc):
    """Create acknowledgement page"""
    add_heading_custom(doc, 'Acknowledgement', level=1, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_paragraph()
    
    ack_text = (
        "I sincerely thank my supervisor, faculty members, classmates, and family for their guidance and support "
        "throughout this final year project. Their feedback during planning, implementation, and evaluation phases "
        "helped improve both the system quality and this report."
    )
    add_paragraph_custom(doc, ack_text, font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_paragraph()
    doc.add_paragraph()
    doc.add_paragraph()
    
    add_paragraph_custom(doc, 'Student Name', font_size=11)
    add_paragraph_custom(doc, '_' * 30, font_size=11)
    
    add_page_break(doc)

def create_abbreviations(doc):
    """Create abbreviations page"""
    add_heading_custom(doc, 'Abbreviations', level=1, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_paragraph()
    
    add_paragraph_custom(doc, 'The following abbreviations are used throughout this report for consistency.', font_size=11)
    doc.add_paragraph()
    
    abbreviations = [
        ['API', 'Application Programming Interface'],
        ['LLM', 'Large Language Model'],
        ['NLP', 'Natural Language Processing'],
        ['SWOT', 'Strengths, Weaknesses, Opportunities, Threats'],
        ['SDLC', 'Software Development Life Cycle'],
        ['UI', 'User Interface'],
        ['UX', 'User Experience'],
        ['REST', 'Representational State Transfer'],
        ['JWT', 'JSON Web Token'],
        ['CRUD', 'Create, Read, Update, Delete'],
        ['SEO', 'Search Engine Optimization'],
        ['CLI', 'Command Line Interface']
    ]
    
    add_table(doc, abbreviations)
    
    add_page_break(doc)

def create_toc(doc):
    """Create table of contents"""
    add_heading_custom(doc, 'Table of Contents', level=1, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_paragraph()
    
    toc_items = [
        '1 Introduction',
        '    1.1 Brief',
        '    1.2 Relevance to Course Modules',
        '    1.3 Project Background',
        '    1.4 Related Material and Literature',
        '    1.5 Analysis from Literature Review',
        '    1.6 Methodology and Software Lifecycle for This Project',
        '        1.6.1 Rationale behind Selected Methodology',
        '2 Problem Definition',
        '    2.1 Problem Statement',
        '    2.2 Deliverables and Development Requirements',
        '    2.3 Current System',
        '3 Requirement Analysis',
        '    3.1 Use Cases Diagram',
        '    3.2 Functional Requirements',
        '    3.3 Non-Functional Requirements',
        '4 Design and Architecture',
        '    4.1 System Architecture',
        '    4.2 Data Representation',
        '    4.3 Process Flow/Representation',
        '5 Implementation',
        '    5.1 Algorithm',
        '    5.2 External APIs',
        '    5.3 User Interface',
        '6 Testing and Evaluation',
        '    6.1 Manual Testing',
        '        6.1.1 System testing',
        '        6.1.2 Unit Testing',
        '        6.1.3 Functional Testing',
        '        6.1.4 Integration Testing',
        '    6.2 Automated Testing',
        '7 Conclusion and Future Work',
        '    7.1 Conclusion',
        '    7.2 Future Work'
    ]
    
    for item in toc_items:
        add_paragraph_custom(doc, item, font_size=11)
    
    add_page_break(doc)

def create_chapter1(doc):
    """Chapter 1: Introduction"""
    add_heading_custom(doc, '1 Introduction', level=1)
    doc.add_paragraph()
    
    intro_text = (
        "This chapter introduces the IntelEdge AI Competitive Intelligence Platform, its motivation, technical direction, "
        "and expected academic contribution in the context of modern competitor intelligence systems."
    )
    add_paragraph_custom(doc, intro_text, font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_paragraph()
    
    # 1.1 Brief
    add_heading_custom(doc, '1.1 Brief', level=2)
    brief_text = (
        "IntelEdge AI is a FastAPI-based web platform that automates competitive intelligence gathering and analysis. "
        "The system discovers competitors, scrapes and analyzes their websites across multiple dimensions (features, UX, content, "
        "value proposition, conversion, SEO, trust, competitive positioning), and generates strategic recommendations using local "
        "AI models (Ollama with Qwen 2.5). The platform includes multi-user authentication, project management, analysis history "
        "tracking, context-aware chat support for strategy planning, and interactive dashboards for visualizing competitive insights."
    )
    add_paragraph_custom(doc, brief_text, font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_paragraph()
    
    # 1.2 Relevance to Course Modules
    add_heading_custom(doc, '1.2 Relevance to Course Modules', level=2)
    relevance_text = (
        "The project applies concepts from Software Engineering (SDLC methodologies, modular design patterns, version control), "
        "Artificial Intelligence (natural language processing, LLM integration, signal interpretation and model-assisted summaries), "
        "Database Systems (SQLite schema design, CRUD operations, user-scoped data handling, database normalization), "
        "Web Engineering (RESTful API design, frontend-backend integration, responsive UI), "
        "Human Computer Interaction (dashboard usability, information architecture, user experience design), and "
        "Software Testing (unit testing, functional testing, integration testing, and system testing methodologies)."
    )
    add_paragraph_custom(doc, relevance_text, font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_paragraph()
    
    # 1.3 Project Background
    add_heading_custom(doc, '1.3 Project Background', level=2)
    background_text = (
        "Small and medium businesses often monitor competitors manually through scattered web pages, social media updates, "
        "and pricing announcements. This process is slow, inconsistent, resource-intensive, and difficult to justify in "
        "executive meetings. Traditional competitive analysis requires dedicated analysts, is prone to human bias, and "
        "produces reports that become outdated quickly. The IntelEdge AI project was designed to convert noisy competitor "
        "updates into evidence-backed priorities with clear next actions, enabling businesses to make data-driven strategic "
        "decisions without requiring a large analyst team."
    )
    add_paragraph_custom(doc, background_text, font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_paragraph()
    
    # 1.4 Related Material and Literature
    add_heading_custom(doc, '1.4 Related Material and Literature', level=2)
    literature_text = (
        "Existing market intelligence products like Crayon, Klue, and Kompyte provide rich dashboards and monitoring capabilities "
        "but are often expensive (starting from $500/month) or too generic for startup-scale deployments. Academic research emphasizes "
        "combining structured data pipelines with explainable decision logic. Porter's Five Forces framework and SWOT analysis remain "
        "foundational for competitive strategy. Recent work in NLP and web scraping automation shows promise for reducing manual effort. "
        "This project follows industry best practices by prioritizing explainable AI, deterministic scoring where possible, and "
        "privacy-focused local model execution using Ollama rather than cloud-based APIs."
    )
    add_paragraph_custom(doc, literature_text, font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_paragraph()
    
    # 1.5 Analysis from Literature Review
    add_heading_custom(doc, '1.5 Analysis from Literature Review (in the context of your project)', level=2)
    analysis_text = (
        "Literature review and competitive product analysis revealed that black-box AI summaries reduce user trust when "
        "recommendations are not traceable to source evidence. Users need to understand why a particular competitor is flagged "
        "as a threat or opportunity. Therefore, this project anchored each recommendation to explicit evidence extracted from "
        "websites (scraped content, feature comparisons, scoring metrics), confidence scores based on data quality, urgency estimates, "
        "and risk assessment windows. The system provides both automated insights and raw data access, allowing users to validate "
        "AI recommendations. This transparency improved user confidence during testing and evaluation phases."
    )
    add_paragraph_custom(doc, analysis_text, font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_paragraph()
    
    # 1.6 Methodology and Software Lifecycle
    add_heading_custom(doc, '1.6 Methodology and Software Lifecycle for This Project', level=2)
    methodology_text = (
        "An iterative and incremental SDLC was adopted for this project. Development was organized into six major iterations: "
        "(1) user authentication and profile management, (2) project and competitor management, "
        "(3) web scraping and analysis engine development, (4) dashboard and visualization implementation, "
        "(5) AI chat assistant integration for strategy planning, and (6) comprehensive testing and deployment preparation. "
        "Each iteration delivered one stable, deployable capability. Feedback from each cycle was used to refine system reliability, "
        "UI consistency, analysis accuracy, and output coherence. Version control was maintained using Git, and modular architecture "
        "allowed parallel development of frontend and backend components."
    )
    add_paragraph_custom(doc, methodology_text, font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_paragraph()
    
    # 1.6.1 Rationale
    add_heading_custom(doc, '1.6.1 Rationale behind Selected Methodology', level=3)
    rationale_text = (
        "A fully linear waterfall model was avoided because requirements evolved during implementation. Initial scope included only "
        "single-user analysis, but user feedback indicated need for multi-user support, project management, and history tracking. "
        "The chat assistant feature was added mid-development after recognizing that users needed help interpreting analysis results. "
        "Agile principles allowed controlled feature expansion while maintaining stability. Each sprint ended with a working prototype "
        "that could be demonstrated and tested. This flexibility was crucial for incorporating feedback and adapting to technical challenges "
        "such as Ollama integration issues, web scraping reliability, and frontend-backend communication patterns."
    )
    add_paragraph_custom(doc, rationale_text, font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    
    add_page_break(doc)

def create_chapter2(doc):
    """Chapter 2: Problem Definition"""
    add_heading_custom(doc, '2 Problem Definition', level=1)
    doc.add_paragraph()
    
    intro_text = (
        "This chapter defines the business and technical problems addressed by the IntelEdge AI platform and clarifies "
        "expected outcomes, constraints, and practical deliverables."
    )
    add_paragraph_custom(doc, intro_text, font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_paragraph()
    
    # 2.1 Problem Statement
    add_heading_custom(doc, '2.1 Problem Statement', level=2)
    problem_text = (
        "The key problem is to provide timely, trustworthy, and actionable competitive intelligence without requiring a large "
        "analyst team or expensive third-party subscriptions. Small and medium businesses struggle with: "
        "(1) Manual, time-consuming competitor monitoring across multiple websites and channels, "
        "(2) Inconsistent analysis quality and subjective bias in human-generated reports, "
        "(3) Difficulty converting scattered competitive data into clear strategic actions, "
        "(4) Lack of historical tracking and trend analysis capabilities, "
        "(5) High cost of commercial competitive intelligence platforms ($500-2000/month), and "
        "(6) Privacy concerns with cloud-based AI services processing sensitive business data. "
        "The system must ingest competitor signals, evaluate them consistently using both deterministic rules and AI analysis, "
        "and convert them into concise strategic recommendations that are understandable by founders, managers, and non-technical stakeholders."
    )
    add_paragraph_custom(doc, problem_text, font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_paragraph()
    
    # 2.2 Deliverables
    add_heading_custom(doc, '2.2 Deliverables and Development Requirements', level=2)
    deliverables_text = (
        "Major deliverables include: "
        "(1) Multi-user web application with secure authentication and session management, "
        "(2) Project management system for organizing competitive analysis initiatives, "
        "(3) Automated competitor discovery engine using web search and AI classification, "
        "(4) Web scraping module for extracting competitor website content and features, "
        "(5) Multi-dimensional analysis engine scoring 8 competitive aspects, "
        "(6) AI-powered strategic recommendation generator using local LLM, "
        "(7) Analysis history tracking with SQLite database persistence, "
        "(8) Context-aware chat assistant for strategy planning and insight exploration, "
        "(9) Interactive dashboard with visualizations and KPI tracking, "
        "(10) Deployable production package with startup scripts, documentation, and installation guides."
    )
    add_paragraph_custom(doc, deliverables_text, font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_paragraph()
    
    add_paragraph_custom(doc, 'Key technical requirements include:', font_size=11, bold=True)
    requirements = [
        'Backend: Python 3.8+, FastAPI framework, SQLite databases',
        'Frontend: React 18, TypeScript, TailwindCSS, responsive design',
        'AI: Ollama runtime with Qwen 2.5 model for local inference',
        'Web Scraping: BeautifulSoup4, Requests library with timeout handling',
        'Authentication: JWT-like token system with session management',
        'Database: Four SQLite databases for users, projects, analyses, and strategies',
        'Deployment: Cross-platform support (Windows, Linux, macOS)'
    ]
    for req in requirements:
        para = doc.add_paragraph(style='List Bullet')
        para.add_run(req).font.size = Pt(11)
    doc.add_paragraph()
    
    # 2.3 Current System
    add_heading_custom(doc, '2.3 Current System', level=2)
    current_text = (
        "Before implementation of IntelEdge AI, competitor monitoring relied on ad hoc manual processes. Users maintained "
        "spreadsheets with competitor URLs, manually visited websites to check for updates, took screenshots and notes in "
        "documents, and conducted quarterly analysis reviews. Evidence was fragmented across multiple files, decisions were "
        "delayed due to analysis overhead, and historical comparisons were difficult. Strategy discussions happened in meetings "
        "without documented analysis backing. The proposed platform centralizes these scattered tasks into a unified, automated "
        "workflow from data intake to strategic recommendation generation."
    )
    add_paragraph_custom(doc, current_text, font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_paragraph()
    doc.add_paragraph()
    
    # Add screenshot
    add_paragraph_custom(doc, 'Figure 2.1 presents the application dashboard and analysis workflow view used during evaluation.', 
                         font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_paragraph()
    
    add_image_with_caption(doc, screenshots['dashboard'], 'Figure 2.1: Dashboard and analysis workflow snapshot', width_inches=6)
    doc.add_paragraph()
    doc.add_paragraph()
    
    # Comparison table
    add_paragraph_custom(doc, 'Table 2.1 compares existing manual competitor tracking with the proposed system approach.', 
                         font_size=11, alignment=WD_ALIGN_PARAGRAPH.JUSTIFY)
    doc.add_paragraph()
    
    table_data = [
        ['Manual competitor tracking', 'Slow and inconsistent updates', 'Delayed strategic response'],
        ['Scattered evidence in notes/chats', 'Low traceability of decisions', 'Reduced executive confidence'],
        ['Subjective human analysis', 'Inconsistent quality and bias', 'Unreliable recommendations'],
        ['No historical tracking', 'Cannot identify trends', 'Missed opportunities']
    ]
    add_table(doc, table_data, headers=['Existing Practice', 'Observed Issue', 'Operational Impact'])
    doc.add_paragraph()
    
    add_paragraph_custom(doc, 'Table 2.1: Existing practice vs proposed platform', 
                         font_size=10, italic=True, alignment=WD_ALIGN_PARAGRAPH.CENTER)
    doc.add_paragraph()
    
    add_paragraph_custom(doc, 'Key deliverable highlights:', font_size=11, bold=True)
    highlights = [
        'Unified dashboard with evidence-based strategic recommendations',
        'Multi-user workspace with analysis run history and version tracking',
        'Context-aware AI chat assistant for strategy exploration',
        'Automated web scraping with 8-dimensional competitive scoring',
        'Local AI processing ensuring data privacy and security'
    ]
    for highlight in highlights:
        para = doc.add_paragraph(style='List Bullet')
        para.add_run(highlight).font.size = Pt(11)
    
    add_page_break(doc)

# ... CONTINUED IN NEXT MESSAGE DUE TO LENGTH ...
