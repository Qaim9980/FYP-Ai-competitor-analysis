"""
FastAPI Backend Server for IntelEdge AI
Connects React frontend to Python backend modules
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import sqlite3
import json
import os
from datetime import datetime

# Database paths
PROJECTS_DB = "projects.db"
ANALYSIS_DB = "analysis_history.db"
USER_PROFILES_DIR = "user_profiles"

def initialize_databases():
    """Initialize database schema if not exists"""
    try:
        conn = sqlite3.connect(PROJECTS_DB)
        cursor = conn.cursor()
        
        # Projects table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                project_name TEXT NOT NULL,
                website_url TEXT NOT NULL UNIQUE,
                website_name TEXT,
                description TEXT,
                industry TEXT,
                status TEXT DEFAULT 'active',
                is_owned_by_user INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Project analyses table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS project_analyses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                analysis_id INTEGER NOT NULL,
                analysis_name TEXT NOT NULL,
                competitor_websites TEXT NOT NULL,
                overall_score REAL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects (id)
            )
        ''')
        
        # Project notes table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS project_notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                note_type TEXT,
                content TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects (id)
            )
        ''')
        
        conn.commit()
        conn.close()
        print("Database initialized successfully")
    except Exception as e:
        print(f"Database initialization error: {e}")

app = FastAPI(title="AI Strategy Advisor API")

# Initialize databases on startup
initialize_databases()

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic models
class Project(BaseModel):
    name: str
    website_url: str
    website_name: Optional[str] = None
    description: Optional[str] = None
    industry: Optional[str] = None

class Analysis(BaseModel):
    project_id: int
    competitor_websites: List[str]

# Helper functions
def get_db_connection(db_path: str):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn

@app.get("/")
def root():
    return {"message": "AI Strategy Advisor API", "status": "running"}

# User endpoints
@app.get("/api/users/current")
def get_current_user():
    """Get current user profile"""
    profiles_dir = USER_PROFILES_DIR
    if os.path.exists(profiles_dir):
        profiles = [f for f in os.listdir(profiles_dir) if f.endswith('.json')]
        if profiles:
            with open(os.path.join(profiles_dir, profiles[0])) as f:
                profile = json.load(f)
                return {
                    "id": profile.get("user_id", "1"),
                    "name": profile.get("name", "User"),
                    "email": profile.get("email", "user@example.com"),
                    "profile": profile
                }
    return {"id": "1", "name": "Demo User", "email": "demo@inteledge.ai"}

# Project endpoints
@app.get("/api/projects")
def get_projects(user_id: str = "demo"):
    """Get all projects for a user"""
    try:
        conn = get_db_connection(PROJECTS_DB)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT p.*, 
                   COUNT(pa.id) as analysis_count,
                   MAX(pa.created_at) as last_analysis
            FROM projects p
            LEFT JOIN project_analyses pa ON p.id = pa.project_id
            WHERE p.user_id = ? OR p.user_id = 'demo'
            GROUP BY p.id
            ORDER BY p.updated_at DESC
        """, (user_id,))
        
        projects = []
        for row in cursor.fetchall():
            projects.append({
                "id": row["id"],
                "name": row["project_name"],
                "website_url": row["website_url"],
                "website_name": row["website_name"],
                "description": row["description"],
                "industry": row["industry"],
                "status": row["status"],
                "analysis_count": row["analysis_count"] or 0,
                "last_analysis": row["last_analysis"],
                "created_at": row["created_at"],
                "updated_at": row["updated_at"]
            })
        
        conn.close()
        return projects
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/projects")
def create_project(project: Project, user_id: str = "demo"):
    """Create a new project"""
    try:
        conn = get_db_connection(PROJECTS_DB)
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO projects (user_id, project_name, website_url, website_name, description, industry)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (user_id, project.name, project.website_url, project.website_name, 
              project.description, project.industry))
        
        project_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return {"id": project_id, "message": "Project created successfully"}
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Project with this URL already exists")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/projects/{project_id}")
def get_project(project_id: int):
    """Get project details"""
    try:
        conn = get_db_connection(PROJECTS_DB)
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
        row = cursor.fetchone()
        
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")
        
        project = dict(row)
        
        # Get analyses for this project
        cursor.execute("""
            SELECT * FROM project_analyses 
            WHERE project_id = ? 
            ORDER BY created_at DESC
        """, (project_id,))
        
        analyses = [dict(r) for r in cursor.fetchall()]
        project["analyses"] = analyses
        
        conn.close()
        return project
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Analysis endpoints
@app.get("/api/analyses")
def get_analyses(user_id: str = "demo"):
    """Get all analyses"""
    try:
        conn = get_db_connection(PROJECTS_DB)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT pa.*, p.project_name, p.website_url
            FROM project_analyses pa
            JOIN projects p ON pa.project_id = p.id
            WHERE p.user_id = ? OR p.user_id = 'demo'
            ORDER BY pa.created_at DESC
        """, (user_id,))
        
        analyses = []
        for row in cursor.fetchall():
            analyses.append({
                "id": row["id"],
                "project_id": row["project_id"],
                "project_name": row["project_name"],
                "analysis_name": row["analysis_name"],
                "competitor_websites": row["competitor_websites"],
                "overall_score": row["overall_score"],
                "created_at": row["created_at"]
            })
        
        conn.close()
        return analyses
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/analyses/{analysis_id}")
def get_analysis(analysis_id: int):
    """Get analysis details"""
    try:
        conn = get_db_connection(PROJECTS_DB)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT pa.*, p.project_name, p.website_url
            FROM project_analyses pa
            JOIN projects p ON pa.project_id = p.id
            WHERE pa.id = ?
        """, (analysis_id,))
        
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Analysis not found")
        
        analysis = dict(row)
        conn.close()
        return analysis
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/analyses/run")
def run_analysis(analysis: Analysis):
    """Trigger competitive analysis"""
    try:
        # This would call Competitive_Analysis.py
        # For now, return a mock response
        return {
            "status": "started",
            "message": "Analysis started successfully",
            "analysis_id": 1
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Dashboard stats
@app.get("/api/dashboard/stats")
def get_dashboard_stats(user_id: str = "demo"):
    """Get dashboard statistics"""
    try:
        conn = get_db_connection(PROJECTS_DB)
        cursor = conn.cursor()
        
        # Total projects
        cursor.execute("SELECT COUNT(*) as count FROM projects WHERE user_id = ? OR user_id = 'demo'", (user_id,))
        total_projects = cursor.fetchone()["count"]
        
        # Total analyses
        cursor.execute("""
            SELECT COUNT(*) as count FROM project_analyses pa
            JOIN projects p ON pa.project_id = p.id
            WHERE p.user_id = ? OR p.user_id = 'demo'
        """, (user_id,))
        total_analyses = cursor.fetchone()["count"]
        
        conn.close()
        
        return {
            "total_projects": total_projects,
            "total_analyses": total_analyses,
            "active_users": 1,
            "success_rate": 94
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
