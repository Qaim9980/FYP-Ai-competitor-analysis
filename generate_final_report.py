#!/usr/bin/env python3
"""
Generate Final Project Report for Competitive Intelligence Platform
"""

try:
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH
except ImportError:
    print("Installing required packages...")
    import subprocess
    import sys
    subprocess.check_call([sys.executable, "-m", "pip", "install", "python-docx", "Pillow", "-q"])
    from docx import Document
    from docx.shared import Inches, Pt, RGBColor
    from docx.enum.text import WD_ALIGN_PARAGRAPH

import os
from datetime import datetime

# Screenshot paths (Windows paths)
screenshots = {
    'dashboard': r'C:\Users\Malik\Pictures\Screenshots\dashboard.png',
    'projects': r'C:\Users\Malik\Pictures\Screenshots\projects.png',
    'analysis': r'C:\Users\Malik\Pictures\Screenshots\analysis.png',
    'settings': r'C:\Users\Malik\Pictures\Screenshots\settings.png',
    'strategy': r'C:\Users\Malik\Pictures\Screenshots\strategy chat and notes.png',
}

def add_heading(doc, text, level=1):
    """Add a formatted heading"""
    heading = doc.add_heading(text, level=level)
    heading.alignment = WD_ALIGN_PARAGRAPH.LEFT
    return heading

def add_paragraph(doc, text, bold=False, italic=False):
    """Add a formatted paragraph"""
    para = doc.add_paragraph()
    run = para.add_run(text)
    run.font.size = Pt(11)
    run.font.name = 'Calibri'
    if bold:
        run.bold = True
    if italic:
        run.italic = True
    return para

def add_image_if_exists(doc, img_path, width_inches=6):
    """Add image to document if it exists"""
    if os.path.exists(img_path):
        try:
            doc.add_picture(img_path, width=Inches(width_inches))
            last_paragraph = doc.paragraphs[-1]
            last_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            return True
        except Exception as e:
            add_paragraph(doc, f"[Image not available: {os.path.basename(img_path)}]", italic=True)
            return False
    else:
        add_paragraph(doc, f"[Image not found: {os.path.basename(img_path)}]", italic=True)
        return False

def create_final_report():
    """Create the final project report"""
    doc = Document()
    
    # Title Page
    title = doc.add_heading('Competitive Intelligence Platform', 0)
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    
    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run('AI-Powered Strategic Analysis System')
    run.font.size = Pt(16)
    run.font.name = 'Calibri'
    
    doc.add_paragraph()
    doc.add_paragraph()
    
    # Project Details
    details = doc.add_paragraph()
    details.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = details.add_run(f'Final Year Project Report\n{datetime.now().strftime("%B %Y")}')
    run.font.size = Pt(12)
    
    doc.add_page_break()
    
    # Table of Contents
    add_heading(doc, 'Table of Contents', 1)
    toc_items = [
        '1. Executive Summary',
        '2. Introduction',
        '3. System Architecture',
        '4. Features and Functionality',
        '5. Technology Stack',
        '6. Implementation Details',
        '7. User Interface',
        '8. Results and Screenshots',
        '9. Conclusion',
        '10. Future Enhancements'
    ]
    for item in toc_items:
        doc.add_paragraph(item, style='List Number')
    
    doc.add_page_break()
    
    # 1. Executive Summary
    add_heading(doc, '1. Executive Summary', 1)
    add_paragraph(doc, 
        'The Competitive Intelligence Platform is a comprehensive AI-powered solution designed to help '
        'businesses analyze competitors, identify market opportunities, and develop strategic plans. '
        'The platform leverages local AI models (Ollama) for privacy-focused analysis, web scraping '
        'for data collection, and natural language processing for insights generation.')
    
    add_paragraph(doc, 
        'Key capabilities include automated competitor discovery, multi-dimensional competitive analysis, '
        'AI-powered strategy chat, and comprehensive reporting. The system is built with a modern tech '
        'stack featuring Python backend (FastAPI), React frontend, and SQLite databases.')
    
    doc.add_page_break()
    
    # 2. Introduction
    add_heading(doc, '2. Introduction', 1)
    
    add_heading(doc, '2.1 Problem Statement', 2)
    add_paragraph(doc, 
        'In today\'s competitive business environment, organizations need timely and actionable intelligence '
        'about their competitors. Traditional competitive analysis is time-consuming, manual, and often '
        'outdated by the time it\'s completed. There is a need for an automated, AI-driven solution that '
        'can continuously monitor competitors and provide strategic insights.')
    
    add_heading(doc, '2.2 Objectives', 2)
    objectives = [
        'Automate competitor discovery and data collection',
        'Provide AI-powered competitive analysis and insights',
        'Enable strategic planning through interactive AI chat',
        'Deliver actionable recommendations and SWOT analysis',
        'Ensure data privacy through local AI processing'
    ]
    for obj in objectives:
        doc.add_paragraph(obj, style='List Bullet')
    
    add_heading(doc, '2.3 Scope', 2)
    add_paragraph(doc, 
        'The platform covers end-to-end competitive intelligence workflows including user onboarding, '
        'project management, competitor discovery, automated analysis, strategy planning, and reporting. '
        'The system is designed for small to medium businesses and startups seeking competitive advantages.')
    
    doc.add_page_break()
    
    # 3. System Architecture
    add_heading(doc, '3. System Architecture', 1)
    
    add_heading(doc, '3.1 High-Level Architecture', 2)
    add_paragraph(doc, 
        'The system follows a three-tier architecture:')
    
    add_paragraph(doc, '• Presentation Layer: React-based web interface with responsive design', bold=False)
    add_paragraph(doc, '• Business Logic Layer: Python FastAPI backend with modular components', bold=False)
    add_paragraph(doc, '• Data Layer: SQLite databases for persistent storage', bold=False)
    
    add_heading(doc, '3.2 Core Components', 2)
    components = {
        'Onboarding Module': 'Handles user registration and profile creation',
        'Project Manager': 'Manages competitive analysis projects',
        'Competitor Discovery': 'Automated web scraping and competitor identification',
        'Analysis Engine': 'Multi-process analysis with AI-powered insights',
        'Strategy Chat': 'Interactive AI assistant for strategic planning',
        'Analysis Manager': 'Results viewing and report generation'
    }
    
    for comp, desc in components.items():
        add_paragraph(doc, f'{comp}: {desc}', bold=False)
    
    doc.add_page_break()
    
    # 4. Features and Functionality
    add_heading(doc, '4. Features and Functionality', 1)
    
    add_heading(doc, '4.1 User Management', 2)
    add_paragraph(doc, 
        '• Secure authentication with JWT tokens\n'
        '• User profile management\n'
        '• Session handling and authorization')
    
    add_heading(doc, '4.2 Project Management', 2)
    add_paragraph(doc, 
        '• Create and manage multiple analysis projects\n'
        '• Define target markets and industries\n'
        '• Track project status and history')
    
    add_heading(doc, '4.3 Competitor Discovery', 2)
    add_paragraph(doc, 
        '• Automated competitor identification using web search\n'
        '• Data extraction from competitor websites\n'
        '• Company information aggregation')
    
    add_heading(doc, '4.4 Competitive Analysis', 2)
    add_paragraph(doc, 
        '• Multi-dimensional analysis framework\n'
        '• SWOT analysis generation\n'
        '• Market positioning insights\n'
        '• Strengths and weaknesses identification\n'
        '• Opportunity and threat assessment')
    
    add_heading(doc, '4.5 Strategy Planning', 2)
    add_paragraph(doc, 
        '• Interactive AI chat interface\n'
        '• Context-aware strategic recommendations\n'
        '• Strategy notes and documentation\n'
        '• Markdown support for formatted outputs')
    
    add_heading(doc, '4.6 Analysis Management', 2)
    add_paragraph(doc, 
        '• View historical analyses\n'
        '• Delete and manage analysis records\n'
        '• Export capabilities\n'
        '• Real-time progress tracking')
    
    doc.add_page_break()
    
    # 5. Technology Stack
    add_heading(doc, '5. Technology Stack', 1)
    
    add_heading(doc, '5.1 Backend Technologies', 2)
    backend_tech = [
        'Python 3.8+',
        'FastAPI - Modern web framework',
        'SQLite - Lightweight database',
        'Ollama - Local AI model runtime',
        'BeautifulSoup4 - Web scraping',
        'Requests - HTTP client',
        'Pydantic - Data validation'
    ]
    for tech in backend_tech:
        doc.add_paragraph(tech, style='List Bullet')
    
    add_heading(doc, '5.2 Frontend Technologies', 2)
    frontend_tech = [
        'React 18 - UI framework',
        'TypeScript - Type-safe JavaScript',
        'Vite - Build tool',
        'TailwindCSS - Utility-first CSS',
        'React Router - Navigation',
        'React Markdown - Markdown rendering',
        'Recharts - Data visualization',
        'Lucide React - Icon library'
    ]
    for tech in frontend_tech:
        doc.add_paragraph(tech, style='List Bullet')
    
    add_heading(doc, '5.3 AI/ML Technologies', 2)
    add_paragraph(doc, 
        '• Ollama (Qwen 2.5 model) - Local LLM for analysis and chat\n'
        '• Natural Language Processing for text analysis\n'
        '• Pattern recognition for competitor identification')
    
    doc.add_page_break()
    
    # 6. Implementation Details
    add_heading(doc, '6. Implementation Details', 1)
    
    add_heading(doc, '6.1 Backend Implementation', 2)
    add_paragraph(doc, 
        'The backend is structured into modular Python components, each responsible for specific functionality. '
        'The FastAPI server exposes RESTful endpoints for all operations. Key implementation highlights include:')
    
    add_paragraph(doc, 
        '• Multiprocess analysis workers for concurrent processing\n'
        '• Database connection pooling for efficiency\n'
        '• JWT-based authentication and authorization\n'
        '• Error handling and logging mechanisms\n'
        '• Async operations for non-blocking I/O')
    
    add_heading(doc, '6.2 Frontend Implementation', 2)
    add_paragraph(doc, 
        'The frontend follows React best practices with component-based architecture. Implementation features include:')
    
    add_paragraph(doc, 
        '• Custom hooks for state management\n'
        '• API utility layer for backend communication\n'
        '• Responsive design with TailwindCSS\n'
        '• Route protection and authentication flow\n'
        '• Real-time updates using polling mechanisms')
    
    add_heading(doc, '6.3 Database Schema', 2)
    add_paragraph(doc, 
        'The system uses four main SQLite databases:')
    
    db_info = [
        'users.db - User accounts and authentication',
        'projects.db - Project information and metadata',
        'analysis_history.db - Analysis results and reports',
        'strategy_history.db - Strategy chat sessions and notes'
    ]
    for db in db_info:
        doc.add_paragraph(db, style='List Bullet')
    
    doc.add_page_break()
    
    # 7. User Interface
    add_heading(doc, '7. User Interface', 1)
    add_paragraph(doc, 
        'The user interface is designed with focus on usability and efficiency. Key pages include:')
    
    add_heading(doc, '7.1 Dashboard', 2)
    add_paragraph(doc, 
        'Provides an overview of projects, recent analyses, and quick action buttons. '
        'Shows statistics and system status at a glance.')
    
    add_heading(doc, '7.2 Projects Page', 2)
    add_paragraph(doc, 
        'Lists all competitive analysis projects with filtering and sorting capabilities. '
        'Allows creation of new projects and management of existing ones.')
    
    add_heading(doc, '7.3 Analysis Page', 2)
    add_paragraph(doc, 
        'Displays detailed analysis results including SWOT analysis, competitive positioning, '
        'recommendations, and insights. Features visualizations and exportable reports.')
    
    add_heading(doc, '7.4 Strategy Chat', 2)
    add_paragraph(doc, 
        'Interactive chat interface with AI assistant. Supports markdown formatting, '
        'context-aware responses, and strategy note-taking.')
    
    add_heading(doc, '7.5 Settings', 2)
    add_paragraph(doc, 
        'User profile management, application configuration, and system preferences.')
    
    doc.add_page_break()
    
    # 8. Results and Screenshots
    add_heading(doc, '8. Results and Screenshots', 1)
    
    add_heading(doc, '8.1 Dashboard', 2)
    add_paragraph(doc, 'The main dashboard provides a comprehensive overview of the system:')
    add_image_if_exists(doc, screenshots['dashboard'])
    doc.add_paragraph()
    
    add_heading(doc, '8.2 Projects Management', 2)
    add_paragraph(doc, 'Project listing and management interface:')
    add_image_if_exists(doc, screenshots['projects'])
    doc.add_paragraph()
    
    add_heading(doc, '8.3 Analysis Results', 2)
    add_paragraph(doc, 'Detailed competitive analysis output:')
    add_image_if_exists(doc, screenshots['analysis'])
    doc.add_paragraph()
    
    add_heading(doc, '8.4 Strategy Planning', 2)
    add_paragraph(doc, 'AI-powered strategy chat with markdown support:')
    add_image_if_exists(doc, screenshots['strategy'])
    doc.add_paragraph()
    
    add_heading(doc, '8.5 Settings', 2)
    add_paragraph(doc, 'User settings and configuration:')
    add_image_if_exists(doc, screenshots['settings'])
    doc.add_paragraph()
    
    doc.add_page_break()
    
    # 9. Conclusion
    add_heading(doc, '9. Conclusion', 1)
    add_paragraph(doc, 
        'The Competitive Intelligence Platform successfully delivers an end-to-end solution for '
        'automated competitive analysis and strategic planning. The system demonstrates the effective '
        'integration of AI technologies with traditional business intelligence tools.')
    
    add_paragraph(doc, 
        'Key achievements include:')
    
    achievements = [
        'Fully functional web-based platform with modern UI',
        'Automated competitor discovery and data collection',
        'AI-powered analysis with local processing for privacy',
        'Interactive strategy planning with conversational AI',
        'Scalable architecture supporting multiple concurrent analyses',
        'Comprehensive documentation and deployment guides'
    ]
    for achievement in achievements:
        doc.add_paragraph(achievement, style='List Bullet')
    
    add_paragraph(doc, 
        'The platform addresses real business needs and provides tangible value through automation, '
        'insights, and strategic guidance.')
    
    doc.add_page_break()
    
    # 10. Future Enhancements
    add_heading(doc, '10. Future Enhancements', 1)
    
    enhancements = [
        'Integration with additional data sources (social media, news APIs)',
        'Real-time monitoring and alerts for competitor activities',
        'Advanced visualization and dashboard customization',
        'Collaborative features for team-based analysis',
        'Export to multiple formats (PDF, Excel, PowerPoint)',
        'Mobile application for on-the-go access',
        'Integration with CRM and business intelligence tools',
        'Machine learning for predictive analytics',
        'Multi-language support',
        'Cloud deployment options (AWS, Azure, GCP)'
    ]
    
    for enhancement in enhancements:
        doc.add_paragraph(enhancement, style='List Bullet')
    
    doc.add_page_break()
    
    # Appendix
    add_heading(doc, 'Appendix', 1)
    
    add_heading(doc, 'A. System Requirements', 2)
    add_paragraph(doc, 
        'Operating System: Windows, Linux, macOS\n'
        'Python: 3.8 or higher\n'
        'Node.js: 18 or higher\n'
        'RAM: 4GB minimum (8GB recommended)\n'
        'Disk Space: 500MB for application + AI models\n'
        'Ollama: Required for AI features')
    
    add_heading(doc, 'B. Installation Instructions', 2)
    add_paragraph(doc, 
        'Detailed installation instructions are available in README.txt. '
        'The system supports both development and production deployment modes.')
    
    add_heading(doc, 'C. API Endpoints', 2)
    add_paragraph(doc, 
        'Complete API documentation is available at http://localhost:8000/docs '
        'when the backend server is running. The API follows RESTful conventions.')
    
    # Save the document
    output_path = 'final report/Competitive_Intelligence_Platform_Final_Report.docx'
    doc.save(output_path)
    print(f"[SUCCESS] Final report generated successfully: {output_path}")
    
    # Check which screenshots were found
    print("\nScreenshot Status:")
    for name, path in screenshots.items():
        status = "[FOUND]" if os.path.exists(path) else "[NOT FOUND]"
        print(f"  {name}: {status}")

if __name__ == "__main__":
    create_final_report()
