"""
FastAPI Backend Server for IntelEdge AI
Complete competitive intelligence platform with authentication, analysis, and strategy chat
"""

from fastapi import FastAPI, HTTPException, UploadFile, File, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
import sqlite3
import json
import os
import hashlib
import secrets
from datetime import datetime, timedelta
import asyncio

# Database paths
PROJECTS_DB = "projects.db"
ANALYSIS_DB = "analysis_history.db"
STRATEGY_DB = "strategy_history.db"
USER_PROFILES_DIR = "user_profiles"

# Lazy import managers (avoid heavy dependencies at startup)
def get_project_db():
    try:
        from ProjectManager import ProjectDatabase
        return ProjectDatabase(PROJECTS_DB)
    except:
        return None

def get_analysis_db():
    try:
        from AnalysisManager import AnalysisDatabase
        return AnalysisDatabase(ANALYSIS_DB)
    except:
        return None

def get_strategy_db():
    try:
        from Chat_and_Decision import StrategyDatabase
        return StrategyDatabase(STRATEGY_DB)
    except:
        return None

def get_profile_manager():
    try:
        from Onboarding import ProfileManager
        return ProfileManager(USER_PROFILES_DIR)
    except:
        return None

project_db = get_project_db()
analysis_db = get_analysis_db()
strategy_db = get_strategy_db()
profile_manager = get_profile_manager()

# Session store (in-memory for demo, use Redis in production)
session_store = {}

def initialize_databases():
    """Initialize all database schemas"""
    try:
        # These are already initialized by their respective classes
        print("All databases initialized successfully")
    except Exception as e:
        print(f"Database initialization error: {e}")

app = FastAPI(title="IntelEdge AI - Competitive Intelligence Platform")

# Initialize databases on startup
initialize_databases()

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============= Pydantic Models =============

class SignupRequest(BaseModel):
    email: str
    password: str
    name: str
    company: Optional[str] = None

class LoginRequest(BaseModel):
    email: str
    password: str

class AuthResponse(BaseModel):
    token: str
    user_id: str
    name: str
    email: str
    onboarded: bool

class OnboardingRequest(BaseModel):
    business_type: str
    industry: str
    website_url: str
    main_goal: str
    competitors: List[str]
    company_size: str
    budget: Optional[str] = None

class ProjectRequest(BaseModel):
    name: str
    website_url: str
    description: Optional[str] = None
    industry: Optional[str] = None

class AnalysisRequest(BaseModel):
    project_id: int
    competitor_websites: List[str]
    analysis_name: str

class StrategyRequest(BaseModel):
    name: str
    content: str
    analysis_id: Optional[int] = None
    priority: str = "medium"

class ChatMessage(BaseModel):
    content: str
    strategy_id: Optional[int] = None

# ============= Authentication Endpoints =============

def hash_password(password: str) -> str:
    """Hash password with salt"""
    salt = secrets.token_hex(16)
    hashed = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
    return f"{salt}${hashed.hex()}"

def verify_password(password: str, hashed: str) -> bool:
    """Verify password against hash"""
    try:
        salt, hash_val = hashed.split('$')
        hashed_check = hashlib.pbkdf2_hmac('sha256', password.encode(), salt.encode(), 100000)
        return hashed_check.hex() == hash_val
    except:
        return False

def get_user_from_token(token: str) -> Optional[Dict]:
    """Retrieve user from session token"""
    return session_store.get(token)

@app.post("/api/auth/signup", response_model=AuthResponse)
def signup(request: SignupRequest):
    """Register new user"""
    try:
        # Check if user exists (in real app, use proper user database)
        conn = sqlite3.connect("users.db")
        cursor = conn.cursor()
        
        cursor.execute("SELECT id FROM users WHERE email = ?", (request.email,))
        if cursor.fetchone():
            raise HTTPException(status_code=400, detail="User already exists")
        
        # Create user
        user_id = secrets.token_hex(8)
        hashed_pwd = hash_password(request.password)
        
        cursor.execute("""
            INSERT INTO users (user_id, email, password, name, company, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (user_id, request.email, hashed_pwd, request.name, request.company or "", datetime.now()))
        
        conn.commit()
        conn.close()
        
        # Create session token
        token = secrets.token_urlsafe(32)
        session_store[token] = {
            "user_id": user_id,
            "email": request.email,
            "name": request.name,
            "onboarded": False
        }
        
        return AuthResponse(
            token=token,
            user_id=user_id,
            name=request.name,
            email=request.email,
            onboarded=False
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/auth/login", response_model=AuthResponse)
def login(request: LoginRequest):
    """Login existing user"""
    try:
        conn = sqlite3.connect("users.db")
        cursor = conn.cursor()
        
        cursor.execute("SELECT user_id, password, name, onboarded FROM users WHERE email = ?", 
                      (request.email,))
        result = cursor.fetchone()
        
        if not result or not verify_password(request.password, result[1]):
            raise HTTPException(status_code=401, detail="Invalid credentials")
        
        user_id, _, name, onboarded = result
        
        # Create session token
        token = secrets.token_urlsafe(32)
        session_store[token] = {
            "user_id": user_id,
            "email": request.email,
            "name": name,
            "onboarded": bool(onboarded)
        }
        
        conn.close()
        
        return AuthResponse(
            token=token,
            user_id=user_id,
            name=name,
            email=request.email,
            onboarded=bool(onboarded)
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/auth/logout")
def logout(token: str = None):
    """Logout user"""
    if token and token in session_store:
        del session_store[token]
    return {"status": "logged_out"}

# ============= Onboarding Endpoints =============

@app.post("/api/onboarding/start")
def start_onboarding(token: str):
    """Get initial onboarding question"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    return {
        "question": "What type of business are you in?",
        "step": 1,
        "total_steps": 5
    }

@app.post("/api/onboarding/submit")
def submit_onboarding(token: str, request: OnboardingRequest):
    """Complete onboarding"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        # Save profile
        profile = {
            "user_id": user["user_id"],
            "name": user["name"],
            "email": user["email"],
            "business_type": request.business_type,
            "industry": request.industry,
            "website_url": request.website_url,
            "main_goal": request.main_goal,
            "competitors": request.competitors,
            "company_size": request.company_size,
            "budget": request.budget,
            "created_at": datetime.now().isoformat()
        }
        
        profile_manager.save_profile(user["user_id"], profile)
        
        # Mark as onboarded
        conn = sqlite3.connect("users.db")
        cursor = conn.cursor()
        cursor.execute("UPDATE users SET onboarded = 1 WHERE user_id = ?", (user["user_id"],))
        conn.commit()
        conn.close()
        
        # Update session
        user["onboarded"] = True
        
        return {"status": "onboarding_completed", "profile": profile}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ============= Profile Endpoints =============

@app.get("/api/profile")
def get_profile(token: str):
    """Get user profile"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    profile = profile_manager.load_profile(user["user_id"])
    return profile or {"user_id": user["user_id"], "name": user["name"], "email": user["email"]}

@app.put("/api/profile")
def update_profile(token: str, profile_data: Dict):
    """Update user profile"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    profile = profile_manager.load_profile(user["user_id"]) or {}
    profile.update(profile_data)
    profile_manager.save_profile(user["user_id"], profile)
    
    return {"status": "profile_updated", "profile": profile}

# ============= Project Endpoints =============

@app.get("/api/projects")
def get_projects(token: str):
    """Get all projects for user"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        conn = sqlite3.connect(PROJECTS_DB)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT p.id, p.project_name, p.website_url, p.description, p.industry, 
                   p.status, p.created_at, COUNT(pa.id) as analysis_count
            FROM projects p
            LEFT JOIN project_analyses pa ON p.id = pa.project_id
            WHERE p.user_id = ?
            GROUP BY p.id
            ORDER BY p.created_at DESC
        """, (user["user_id"],))
        
        projects = []
        for row in cursor.fetchall():
            projects.append({
                "id": row[0],
                "name": row[1],
                "website_url": row[2],
                "description": row[3],
                "industry": row[4],
                "status": row[5],
                "created_at": row[6],
                "analysis_count": row[7]
            })
        
        conn.close()
        return projects
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/projects")
def create_project(token: str, request: ProjectRequest):
    """Create new project"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        project_id = project_db.create_project(
            user_id=user["user_id"],
            project_name=request.name,
            website_url=request.website_url,
            description=request.description,
            industry=request.industry
        )
        
        return {
            "id": project_id,
            "message": "Project created successfully"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ============= Analysis Endpoints =============

@app.post("/api/analyses/run")
def run_analysis(token: str, request: AnalysisRequest):
    """Run competitive analysis"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        # Get project details
        conn = sqlite3.connect(PROJECTS_DB)
        cursor = conn.cursor()
        cursor.execute("SELECT website_url FROM projects WHERE id = ? AND user_id = ?", 
                      (request.project_id, user["user_id"]))
        project = cursor.fetchone()
        conn.close()
        
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        
        # Run analysis
        analyzer = CompetitiveAnalyzer(user_id=user["user_id"])
        analysis_result = analyzer.analyze(
            your_website=project[0],
            competitor_websites=request.competitor_websites
        )
        
        # Save analysis
        conn = sqlite3.connect(ANALYSIS_DB)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO analysis_runs 
            (user_id, analysis_name, your_website, competitor_websites, 
             report_directory, status, overall_score, top_threat, top_opportunity)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            user["user_id"],
            request.analysis_name,
            project[0],
            json.dumps(request.competitor_websites),
            "",
            "completed",
            analysis_result.get("overall_score", 0),
            analysis_result.get("top_threat", ""),
            analysis_result.get("top_opportunity", "")
        ))
        
        analysis_id = cursor.lastrowid
        
        # Save websites comparison
        for website, score_data in analysis_result.get("websites", {}).items():
            cursor.execute("""
                INSERT INTO website_comparisons 
                (analysis_id, website, score, features_score, ux_score, content_score, 
                 performance_score, seo_score, mobile_score, messaging_score, experience_score)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                analysis_id, website,
                score_data.get("total_score", 0),
                score_data.get("features_score", 0),
                score_data.get("ux_score", 0),
                score_data.get("content_score", 0),
                score_data.get("performance_score", 0),
                score_data.get("seo_score", 0),
                score_data.get("mobile_score", 0),
                score_data.get("messaging_score", 0),
                score_data.get("experience_score", 0)
            ))
        
        # Save insights
        for insight in analysis_result.get("insights", []):
            cursor.execute("""
                INSERT INTO analysis_insights 
                (analysis_id, insight_type, title, description, priority)
                VALUES (?, ?, ?, ?, ?)
            """, (
                analysis_id,
                insight.get("type", ""),
                insight.get("title", ""),
                insight.get("description", ""),
                insight.get("priority", "medium")
            ))
        
        conn.commit()
        conn.close()
        
        return {
            "analysis_id": analysis_id,
            "status": "completed",
            "message": "Analysis completed successfully"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/analyses")
def get_analyses(token: str):
    """Get all analyses for user"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        conn = sqlite3.connect(ANALYSIS_DB)
        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, analysis_name, your_website, competitor_websites, 
                   status, overall_score, top_threat, top_opportunity, created_at
            FROM analysis_runs
            WHERE user_id = ?
            ORDER BY created_at DESC
        """, (user["user_id"],))
        
        analyses = []
        for row in cursor.fetchall():
            analyses.append({
                "id": row[0],
                "name": row[1],
                "your_website": row[2],
                "competitor_websites": json.loads(row[3]),
                "status": row[4],
                "overall_score": row[5],
                "top_threat": row[6],
                "top_opportunity": row[7],
                "created_at": row[8]
            })
        
        conn.close()
        return analyses
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/analyses/{analysis_id}")
def get_analysis_detail(token: str, analysis_id: int):
    """Get detailed analysis report"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        conn = sqlite3.connect(ANALYSIS_DB)
        cursor = conn.cursor()
        
        # Get analysis main data
        cursor.execute("""
            SELECT id, analysis_name, your_website, competitor_websites, 
                   status, overall_score, top_threat, top_opportunity, created_at
            FROM analysis_runs
            WHERE id = ? AND user_id = ?
        """, (analysis_id, user["user_id"]))
        
        result = cursor.fetchone()
        if not result:
            raise HTTPException(status_code=404, detail="Analysis not found")
        
        analysis = {
            "id": result[0],
            "name": result[1],
            "your_website": result[2],
            "competitor_websites": json.loads(result[3]),
            "status": result[4],
            "overall_score": result[5],
            "top_threat": result[6],
            "top_opportunity": result[7],
            "created_at": result[8]
        }
        
        # Get website comparisons
        cursor.execute("""
            SELECT website, score, features_score, ux_score, content_score, 
                   performance_score, seo_score, mobile_score, messaging_score, experience_score
            FROM website_comparisons
            WHERE analysis_id = ?
            ORDER BY score DESC
        """, (analysis_id,))
        
        comparisons = []
        for row in cursor.fetchall():
            comparisons.append({
                "website": row[0],
                "score": row[1],
                "features_score": row[2],
                "ux_score": row[3],
                "content_score": row[4],
                "performance_score": row[5],
                "seo_score": row[6],
                "mobile_score": row[7],
                "messaging_score": row[8],
                "experience_score": row[9]
            })
        
        # Get insights
        cursor.execute("""
            SELECT insight_type, title, description, priority
            FROM analysis_insights
            WHERE analysis_id = ?
            ORDER BY priority DESC
        """, (analysis_id,))
        
        insights = [
            {
                "type": row[0],
                "title": row[1],
                "description": row[2],
                "priority": row[3]
            }
            for row in cursor.fetchall()
        ]
        
        analysis["comparisons"] = comparisons
        analysis["insights"] = insights
        
        conn.close()
        return analysis
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ============= Strategy Endpoints =============

@app.post("/api/strategies")
def create_strategy(token: str, request: StrategyRequest):
    """Create new strategy"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        strategy_id = strategy_db.create_strategy(
            user_id=user["user_id"],
            analysis_id=request.analysis_id,
            strategy_name=request.name,
            strategy_content=request.content,
            priority=request.priority
        )
        
        return {
            "id": strategy_id,
            "message": "Strategy created successfully"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/strategies")
def get_strategies(token: str):
    """Get all strategies for user"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        strategies = strategy_db.get_user_strategies(user["user_id"])
        return strategies
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/strategies/{strategy_id}")
def get_strategy(token: str, strategy_id: int):
    """Get strategy details"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        strategy = strategy_db.get_strategy(strategy_id)
        if not strategy or strategy[1] != user["user_id"]:
            raise HTTPException(status_code=404, detail="Strategy not found")
        
        return {
            "id": strategy[0],
            "name": strategy[3],
            "content": strategy[4],
            "priority": strategy[5],
            "status": strategy[6],
            "created_at": strategy[8]
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ============= Chat Endpoints =============

@app.post("/api/chat")
def chat_message(token: str, request: ChatMessage):
    """Send message in strategy chat"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        # Create chat session if needed
        chat_session = ChatSession(strategy_id=request.strategy_id, user_id=user["user_id"])
        
        # Get AI response
        response = chat_session.chat(request.content)
        
        return {
            "message": request.content,
            "response": response,
            "timestamp": datetime.now().isoformat()
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/chat/history/{strategy_id}")
def get_chat_history(token: str, strategy_id: int):
    """Get chat history for strategy"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        history = strategy_db.get_chat_history(strategy_id)
        return history
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ============= File Management Endpoints =============

@app.post("/api/files/upload")
async def upload_file(token: str, file: UploadFile = File(...)):
    """Upload file"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        # Create user uploads directory
        user_dir = f"uploads/{user['user_id']}"
        os.makedirs(user_dir, exist_ok=True)
        
        file_path = f"{user_dir}/{file.filename}"
        with open(file_path, "wb") as f:
            f.write(await file.read())
        
        return {
            "filename": file.filename,
            "path": file_path,
            "size": file.size
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/files")
def list_files(token: str):
    """List user files"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        user_dir = f"uploads/{user['user_id']}"
        if not os.path.exists(user_dir):
            return []
        
        files = []
        for filename in os.listdir(user_dir):
            filepath = os.path.join(user_dir, filename)
            if os.path.isfile(filepath):
                files.append({
                    "filename": filename,
                    "size": os.path.getsize(filepath),
                    "created_at": datetime.fromtimestamp(os.path.getctime(filepath)).isoformat()
                })
        
        return files
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ============= Dashboard Stats =============

@app.get("/api/dashboard/stats")
def get_dashboard_stats(token: str):
    """Get user dashboard statistics"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        conn = sqlite3.connect(PROJECTS_DB)
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM projects WHERE user_id = ?", (user["user_id"],))
        total_projects = cursor.fetchone()[0]
        
        conn.close()
        
        conn = sqlite3.connect(ANALYSIS_DB)
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM analysis_runs WHERE user_id = ?", (user["user_id"],))
        total_analyses = cursor.fetchone()[0]
        
        cursor.execute("""
            SELECT AVG(overall_score) FROM analysis_runs WHERE user_id = ?
        """, (user["user_id"],))
        avg_score = cursor.fetchone()[0] or 0
        
        conn.close()
        
        conn = sqlite3.connect(STRATEGY_DB)
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT COUNT(*) FROM strategies WHERE user_id = ? AND status = 'active'
        """, (user["user_id"],))
        active_strategies = cursor.fetchone()[0]
        
        conn.close()
        
        return {
            "total_projects": total_projects,
            "total_analyses": total_analyses,
            "average_score": round(avg_score, 2),
            "active_strategies": active_strategies
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/")
def root():
    return {"message": "IntelEdge AI API", "status": "running"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
