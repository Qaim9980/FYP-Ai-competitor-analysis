"""
IntelEdge AI Backend API Server

This module provides the main FastAPI application for the competitive intelligence platform.
It handles authentication, project management, analysis execution, and competitor discovery.

Key Features:
- User authentication with session management
- Project and analysis CRUD operations
- Competitor discovery with Ollama AI integration
- Strategy management and chat functionality
- Caching for performance optimization
"""

from fastapi import FastAPI, HTTPException, UploadFile, File, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, validator
from typing import List, Optional, Dict, Any
import sqlite3
import json
import os
import hashlib
import secrets
import threading
import time
import sys
from datetime import datetime, timedelta
import logging
from functools import lru_cache
import asyncio
import importlib.util
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess

# Import existing backend modules
from ProjectManager import ProjectDatabase
from AnalysisManager import AnalysisDatabase
from Chat_and_Decision import StrategyDatabase
from Onboarding import ProfileManager

# Configure logging with structured format
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI application
app = FastAPI(
    title="IntelEdge AI Backend",
    description="Competitive Intelligence Platform API",
    version="1.0.0"
)

# Add GZip compression middleware for responses > 1KB
app.add_middleware(GZipMiddleware, minimum_size=1000)

# CORS configuration - allows frontend to communicate with backend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Thread pool for background tasks (analysis processing)
executor = ThreadPoolExecutor(max_workers=4)

# ============================================================================
# REQUEST MODELS - Define API request/response schemas
# ============================================================================

class SignupRequest(BaseModel):
    """User registration request"""
    email: str
    password: str
    name: str
    company: str
    
    @validator('email')
    def validate_email(cls, v):
        """Ensure email is not empty and has basic format"""
        if not v or '@' not in v:
            raise ValueError('Invalid email address')
        return v.lower().strip()
    
    @validator('password')
    def validate_password(cls, v):
        """Ensure password meets minimum requirements"""
        if len(v) < 6:
            raise ValueError('Password must be at least 6 characters')
        return v

class LoginRequest(BaseModel):
    """User login request"""
    email: str
    password: str

class OnboardingRequest(BaseModel):
    """User onboarding profile data"""
    business_type: str
    industry: str
    website_url: str
    main_goal: str
    competitors: List[str]
    company_size: str
    budget: Optional[str] = None

class ProjectRequest(BaseModel):
    """Project creation/update request"""
    project_name: str
    website_url: str
    description: Optional[str] = None
    industry: Optional[str] = None
    
    @validator('project_name')
    def validate_project_name(cls, v):
        """Ensure project name is not empty"""
        if not v or not v.strip():
            raise ValueError('Project name cannot be empty')
        return v.strip()

class AnalysisRequest(BaseModel):
    """Analysis execution request"""
    project_id: int
    competitor_websites: List[str]
    analysis_name: Optional[str] = None
    
    @validator('competitor_websites')
    def validate_competitors(cls, v):
        """Ensure at least one competitor is provided"""
        if not v or len(v) == 0:
            raise ValueError('At least one competitor website is required')
        return [url.strip() for url in v if url.strip()]

class StrategyRequest(BaseModel):
    """Strategy creation request"""
    strategy_name: str
    strategy_content: str
    analysis_id: Optional[int] = None

class ChatMessage(BaseModel):
    """Chat message request"""
    message: Optional[str] = None
    content: Optional[str] = None
    strategy_id: Optional[int] = None
    context: Optional[str] = None

    def resolved_message(self) -> str:
        """Support both `message` and legacy `content` payloads."""
        return (self.message or self.content or "").strip()

class CompetitorDiscoveryRequest(BaseModel):
    """Competitor discovery request"""
    seed_urls: List[str]
    num_competitors: int = 5
    
    @validator('num_competitors')
    def validate_num_competitors(cls, v):
        """Ensure competitor count is within valid range"""
        if v < 1 or v > 10:
            raise ValueError('Number of competitors must be between 1 and 10')
        return v

# ============================================================================
# DATABASE INITIALIZATION
# ============================================================================

# Initialize database managers with connection pooling
project_db = ProjectDatabase("projects.db")
analysis_db = AnalysisDatabase("analysis_history.db")
strategy_db = StrategyDatabase("strategy_history.db")
profile_manager = ProfileManager("user_profiles")

# ============================================================================
# SESSION MANAGEMENT
# ============================================================================

# In-memory session store (consider Redis for production)
session_store: Dict[str, Dict[str, Any]] = {}
SESSION_TTL = timedelta(hours=24)

# Ollama model configuration
OLLAMA_CODER_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5-coder:1.5b")

# Lazy-loaded competitor discovery engine (initialized on first use)
competitor_discovery_engine = None
competitor_discovery_init_error = None

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def _load_ollama_executor():
    """
    Load Ollama executor for AI-powered analysis.
    
    Returns:
        tuple: (executor_instance, error_message)
               executor_instance is None if loading fails
    """
    ollama_path = Path(__file__).parent / "ollama chat model.py"
    if not ollama_path.exists():
        return None, "ollama chat model.py not found"

    try:
        spec = importlib.util.spec_from_file_location("ollama_chat_model_runtime", str(ollama_path))
        if not spec or not spec.loader:
            return None, "Could not create module spec for Ollama executor"

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        executor_cls = getattr(module, "OllamaProjectExecutor", None)
        if executor_cls is None:
            return None, "OllamaProjectExecutor class not found"

        # Initialize with configured model
        return executor_cls(model=OLLAMA_CODER_MODEL), None
    except Exception as e:
        logger.warning(f"Ollama executor initialization failed: {e}")
        return None, str(e)

def get_competitor_discovery_engine():
    """
    Load competitor discovery module on-demand (lazy loading).
    Uses V2 search-based approach with Ollama analysis.
    
    Returns:
        tuple: (discovery_engine, error_message)
               error_message is None if successful
    """
    global competitor_discovery_engine, competitor_discovery_init_error

    # Return cached instance if already loaded
    if competitor_discovery_engine is not None:
        return competitor_discovery_engine, competitor_discovery_init_error

    discover_path = Path(__file__).parent / "Discover_competitor_v2.py"
    if not discover_path.exists():
        competitor_discovery_init_error = "Discover_competitor_v2.py not found"
        logger.error(competitor_discovery_init_error)
        return None, competitor_discovery_init_error

    # Try to load Ollama (required for V2)
    ollama_executor, ollama_error = _load_ollama_executor()
    if ollama_error:
        competitor_discovery_init_error = f"Ollama required for V2: {ollama_error}"
        logger.error(competitor_discovery_init_error)
        return None, competitor_discovery_init_error

    try:
        spec = importlib.util.spec_from_file_location("discover_competitor_v2", str(discover_path))
        if not spec or not spec.loader:
            competitor_discovery_init_error = "Could not create module spec"
            logger.error(competitor_discovery_init_error)
            return None, competitor_discovery_init_error

        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        discovery_cls = getattr(module, "CompetitorDiscoveryV2", None)
        if discovery_cls is None:
            competitor_discovery_init_error = "CompetitorDiscoveryV2 class not found"
            logger.error(competitor_discovery_init_error)
            return None, competitor_discovery_init_error

        # Initialize discovery engine
        competitor_discovery_engine = discovery_cls(ollama_executor=ollama_executor)
        logger.info("✅ Competitor discovery V2 engine initialized successfully")
        return competitor_discovery_engine, None
    except Exception as e:
        competitor_discovery_init_error = str(e)
        logger.error(f"Failed to initialize competitor discovery V2 engine: {e}")
        import traceback
        traceback.print_exc()
        return None, competitor_discovery_init_error

# ============================================================================
# CACHING FUNCTIONS
# ============================================================================

@lru_cache(maxsize=128)
def get_cached_user_projects(user_id: str, cache_key: int):
    """
    Cache user projects with cache invalidation key.
    Cache is cleared when projects are modified.
    """
    return project_db.get_user_projects(user_id)

@lru_cache(maxsize=128)
def get_cached_user_analyses(user_id: str, cache_key: int):
    """
    Cache user analyses with cache invalidation key.
    Cache is cleared when analyses are modified.
    """
    return analysis_db.get_user_analyses(user_id)

# Cache invalidation counters (incremented on data changes)
_project_cache_key = 0
_analysis_cache_key = 0

def invalidate_project_cache():
    """Invalidate project cache when projects are created/updated"""
    global _project_cache_key
    _project_cache_key += 1
    get_cached_user_projects.cache_clear()

def invalidate_analysis_cache():
    """Invalidate analysis cache when analyses are created/updated"""
    global _analysis_cache_key
    _analysis_cache_key += 1
    get_cached_user_analyses.cache_clear()

# ============================================================================
# AUTHENTICATION HELPERS
# ============================================================================

def hash_password(password: str) -> str:
    """
    Hash password using SHA-256.
    Note: Consider using bcrypt or argon2 for production.
    """
    return hashlib.sha256(password.encode()).hexdigest()

def generate_token() -> str:
    """Generate secure random token for session management"""
    return secrets.token_urlsafe(32)

def get_user_from_token(token: str) -> Optional[Dict]:
    """
    Retrieve user session from token.
    Returns None if token is invalid or expired.
    """
    session = session_store.get(token)
    if not session:
        return None
    
    # TODO: Implement session expiry check
    # if session.get('expires_at') < datetime.now():
    #     del session_store[token]
    #     return None
    
    return session

async def _complete_analysis_job(project_id: int, analysis_id: int):
    """
    Launch analysis in separate process to avoid blocking API.
    Progress is tracked via analysis.log file.
    """
    try:
        # Get analysis details
        analysis = analysis_db.get_analysis(analysis_id)
        if not analysis:
            logger.error(f"Analysis {analysis_id} not found")
            return
        
        your_website = analysis["your_website"]
        competitor_websites = json.loads(analysis["competitor_websites"]) if isinstance(analysis["competitor_websites"], str) else analysis["competitor_websites"]
        user_id = analysis["user_id"]
        
        # Clear analysis.log
        log_file = Path(__file__).parent / "analysis.log"
        with open(log_file, 'w') as f:
            f.write(f"[{datetime.now().isoformat()}] Starting analysis {analysis_id}\n")
        
        logger.info(f"🚀 Launching analysis {analysis_id} in separate process")
        
        # Launch worker process (non-blocking)
        python_exe = sys.executable
        worker_script = Path(__file__).parent / "analysis_worker.py"
        
        competitor_json = json.dumps(competitor_websites)
        
        # Start process in background
        process = subprocess.Popen(
            [python_exe, str(worker_script), str(analysis_id), user_id, your_website, competitor_json],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=str(Path(__file__).parent)
        )
        
        logger.info(f"✅ Analysis {analysis_id} worker started (PID: {process.pid})")
        
    except Exception as e:
        logger.error(f"❌ Failed to launch analysis worker: {e}")
        try:
            analysis_db.update_analysis(analysis_id, {"status": "failed", "progress": 0})
        except:
            pass

def get_db_connection():
    conn = sqlite3.connect("data/users.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_users_db():
    """Initialize users database"""
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect("data/users.db")
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            email TEXT UNIQUE,
            password TEXT,
            name TEXT,
            company TEXT,
            onboarded INTEGER DEFAULT 0,
            created_at TEXT
        )
    ''')
    conn.commit()
    conn.close()

# Auth Endpoints
@app.post("/api/auth/signup")
def signup(request: SignupRequest):
    """Register new user"""
    init_users_db()
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        user_id = secrets.token_urlsafe(16)
        password_hash = hash_password(request.password)
        now = datetime.now().isoformat()
        
        c.execute('''
            INSERT INTO users (user_id, email, password, name, company, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (user_id, request.email, password_hash, request.name, request.company, now))
        
        conn.commit()
        
        token = generate_token()
        session_store[token] = {
            "user_id": user_id,
            "email": request.email,
            "name": request.name,
            "company": request.company,
            "onboarded": False
        }
        
        return {
            "success": True,
            "token": token,
            "user": {
                "user_id": user_id,
                "email": request.email,
                "name": request.name,
                "company": request.company,
                "onboarded": False
            }
        }
    except sqlite3.IntegrityError:
        raise HTTPException(status_code=400, detail="Email already exists")
    finally:
        conn.close()

@app.post("/api/auth/login")
def login(request: LoginRequest):
    """Login user"""
    init_users_db()
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        password_hash = hash_password(request.password)
        c.execute('SELECT * FROM users WHERE email = ? AND password = ?', 
                  (request.email, password_hash))
        user = c.fetchone()
        
        if not user:
            raise HTTPException(status_code=401, detail="Invalid credentials")

        onboarded = bool(user["onboarded"])
        if not onboarded:
            try:
                profile = profile_manager.load_profile(user["user_id"])
                if profile:
                    onboarded = True
                    c.execute('UPDATE users SET onboarded = 1 WHERE user_id = ?', (user["user_id"],))
                    conn.commit()
            except Exception as profile_error:
                logger.warning(f"Profile lookup failed during login for {user['user_id']}: {profile_error}")
        
        token = generate_token()
        session_store[token] = {
            "user_id": user["user_id"],
            "email": user["email"],
            "name": user["name"],
            "company": user["company"],
            "onboarded": onboarded
        }
        
        return {
            "success": True,
            "token": token,
            "user": {
                "user_id": user["user_id"],
                "email": user["email"],
                "name": user["name"],
                "company": user["company"],
                "onboarded": onboarded
            }
        }
    finally:
        conn.close()

@app.post("/api/auth/logout")
def logout(token: str):
    """Logout user"""
    if token in session_store:
        del session_store[token]
    return {"success": True}

# Onboarding Endpoints
@app.get("/api/onboarding/start")
@app.post("/api/onboarding/start")
def start_onboarding(token: str):
    """Get onboarding start metadata"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")

    return {
        "question": "What type of business are you in?",
        "step": 1,
        "total_steps": 5,
    }

@app.post("/api/onboarding/submit")
def submit_onboarding(token: str, request: OnboardingRequest):
    """Complete user onboarding"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        # Create profile using ProfileManager
        profile = {
            "user_id": user["user_id"],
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
        
        # Update users database to mark as onboarded
        conn = get_db_connection()
        c = conn.cursor()
        c.execute('UPDATE users SET onboarded = 1 WHERE user_id = ?', (user["user_id"],))
        conn.commit()
        conn.close()
        
        session_store[token]["onboarded"] = True
        
        return {"success": True, "message": "Onboarding completed"}
    except Exception as e:
        logger.error(f"Error saving profile: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/profile")
def get_profile(token: str):
    """Get user profile"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        profile = profile_manager.load_profile(user["user_id"])
        if profile:
            return profile
        return {"user_id": user["user_id"], "email": user["email"], "name": user["name"]}
    except Exception as e:
        logger.error(f"Error loading profile: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.put("/api/profile")
def update_profile(token: str, profile_data: Dict[str, Any]):
    """Update user profile"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")

    try:
        profile = profile_manager.load_profile(user["user_id"]) or {}
        profile.update(profile_data)
        profile["user_id"] = user["user_id"]
        profile["email"] = user["email"]
        profile["name"] = profile.get("name") or user["name"]
        profile_manager.save_profile(user["user_id"], profile)
        return {"success": True, "profile": profile}
    except Exception as e:
        logger.error(f"Error updating profile: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Project Endpoints
@app.post("/api/projects")
async def create_project(token: str, request: ProjectRequest):
    """Create new project using ProjectDatabase"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        project_id = project_db.create_project(
            user_id=user["user_id"],
            project_name=request.project_name,
            website_url=request.website_url,
            description=request.description,
            industry=request.industry,
            is_owned=True
        )
        
        if project_id == -1:
            raise HTTPException(status_code=400, detail="Project with this URL already exists in your account")
        
        invalidate_project_cache()  # Invalidate cache after creation
        project = project_db.get_project(project_id)
        return {"success": True, "project": project}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error creating project: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/projects")
async def get_projects(token: str):
    """Get all projects for user with caching"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        # Use cached version
        projects = get_cached_user_projects(user["user_id"], _project_cache_key)
        return projects
    except Exception as e:
        logger.error(f"Error fetching projects: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/projects/{project_id}")
def get_project(project_id: int, token: str):
    """Get specific project"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        project = project_db.get_project(project_id)
        if not project or project["user_id"] != user["user_id"]:
            raise HTTPException(status_code=404, detail="Project not found")
        return project
    except Exception as e:
        logger.error(f"Error fetching project: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Analysis Endpoints
@app.post("/api/analysis/run")
async def run_analysis(token: str, request: AnalysisRequest):
    """Run competitive analysis using AnalysisDatabase"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        # Verify project exists and belongs to user
        project = project_db.get_project(request.project_id)
        if not project or project["user_id"] != user["user_id"]:
            raise HTTPException(status_code=404, detail="Project not found")
        
        # Run analysis
        analysis_name = request.analysis_name or f"Analysis - {project['website_url']}"
        
        # Store analysis in database using save_analysis
        analysis_id = analysis_db.save_analysis(
            user_id=user["user_id"],
            analysis_name=analysis_name,
            your_website=project["website_url"],
            competitor_websites=request.competitor_websites,
            report_directory="reports",
            status="running",
            progress=0,
            overall_score=85.0,
            top_threat="Feature parity",
            top_opportunity="AI capabilities"
        )

        project_db.add_analysis_to_project(
            project_id=request.project_id,
            analysis_id=analysis_id,
            analysis_name=analysis_name,
            competitor_websites=request.competitor_websites,
            overall_score=85.0,
        )

        # Run analysis job asynchronously
        asyncio.create_task(_complete_analysis_job(request.project_id, analysis_id))
        
        invalidate_analysis_cache()  # Invalidate cache
        analysis = analysis_db.get_analysis(analysis_id)
        return {"success": True, "analysis": analysis}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error running analysis: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/analysis")
async def get_all_analyses(token: str):
    """Get all analyses for the current user with caching"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        analyses = get_cached_user_analyses(user["user_id"], _analysis_cache_key)
        return analyses
    except Exception as e:
        logger.error(f"Error fetching analyses: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/analysis/{analysis_id}")
def get_analysis(analysis_id: int, token: str):
    """Get analysis details with no caching"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        # Force fresh read from database
        analysis = analysis_db.get_analysis(analysis_id)
        if not analysis or analysis["user_id"] != user["user_id"]:
            raise HTTPException(status_code=404, detail="Analysis not found")
        
        # Add cache control headers
        from fastapi.responses import JSONResponse
        return JSONResponse(
            content=analysis,
            headers={
                "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
                "Pragma": "no-cache",
                "Expires": "0"
            }
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error fetching analysis: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/analysis/{analysis_id}")
def delete_analysis(analysis_id: int, token: str):
    """Delete an analysis permanently"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        # Verify ownership
        analysis = analysis_db.get_analysis(analysis_id)
        if not analysis or analysis["user_id"] != user["user_id"]:
            raise HTTPException(status_code=404, detail="Analysis not found")
        
        # Delete from database
        success = analysis_db.delete_analysis(analysis_id)
        
        if success:
            invalidate_analysis_cache()
            logger.info(f"User {user['user_id']} deleted analysis {analysis_id}")
            return {"success": True, "message": "Analysis deleted"}
        else:
            raise HTTPException(status_code=500, detail="Failed to delete analysis")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting analysis: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/analysis/{analysis_id}/log")
def get_analysis_log(analysis_id: int, token: str):
    """Get real-time analysis log for progress tracking"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        # Verify analysis belongs to user
        analysis = analysis_db.get_analysis(analysis_id)
        if not analysis or analysis["user_id"] != user["user_id"]:
            raise HTTPException(status_code=404, detail="Analysis not found")
        
        # Read log file
        log_file = Path(__file__).parent / "analysis.log"
        if not log_file.exists():
            return {"logs": [], "status": analysis.get("status", "pending")}
        
        # Read last 100 lines
        with open(log_file, 'r') as f:
            lines = f.readlines()
            recent_logs = lines[-100:] if len(lines) > 100 else lines
        
        # Parse logs for this analysis
        analysis_logs = []
        for line in recent_logs:
            if f"Analysis {analysis_id}" in line or "[PROGRESS]" in line:
                analysis_logs.append(line.strip())
        
        return {
            "logs": analysis_logs,
            "status": analysis.get("status", "pending"),
            "progress": analysis.get("progress", 0)
        }
    except Exception as e:
        logger.error(f"Error reading log: {e}")
        return {"logs": [], "status": "unknown", "error": str(e)}

@app.get("/api/analysis/project/{project_id}")
def get_project_analyses(project_id: int, token: str):
    """Get all analyses for a project"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        # Verify project belongs to user
        project = project_db.get_project(project_id)
        if not project or project["user_id"] != user["user_id"]:
            raise HTTPException(status_code=404, detail="Project not found")
        
        # Get all user analyses
        analyses = analysis_db.get_user_analyses(user["user_id"])
        return analyses
    except Exception as e:
        logger.error(f"Error fetching analyses: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Strategy Endpoints
@app.post("/api/strategies")
def create_strategy(token: str, request: StrategyRequest):
    """Create strategy using StrategyDatabase"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        # Parse strategy_content - can be string or dict
        content = request.strategy_content
        if isinstance(content, str):
            try:
                content = json.loads(content)
            except:
                content = {"description": content}
        
        strategy_id = strategy_db.save_strategy(
            user_id=user["user_id"],
            strategy_name=request.strategy_name,
            strategy_content=content,
            analysis_id=request.analysis_id
        )
        
        return {"success": True, "strategy_id": strategy_id}
    except Exception as e:
        logger.error(f"Error creating strategy: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/strategies/{strategy_id}")
def get_strategy(strategy_id: int, token: str):
    """Get strategy details"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        strategy = strategy_db.get_strategy(strategy_id)
        if not strategy or strategy["user_id"] != user["user_id"]:
            raise HTTPException(status_code=404, detail="Strategy not found")
        return strategy
    except Exception as e:
        logger.error(f"Error fetching strategy: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/strategies")
def get_user_strategies(token: str):
    """Get all strategies for user"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        strategies = strategy_db.get_user_strategies(user["user_id"])
        return strategies
    except Exception as e:
        logger.error(f"Error fetching strategies: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Chat Endpoints
@app.post("/api/chat")
def send_chat_message(token: str, request: ChatMessage):
    """Send chat message and get AI response"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        message_text = request.resolved_message()
        if not message_text:
            raise HTTPException(status_code=400, detail="Message content is required")

        now = datetime.now().isoformat()
        
        # Save user message to chat history
        if request.strategy_id:
            strategy_db.save_chat_message(
                user_id=user["user_id"],
                message_type="user",
                content=message_text,
                strategy_id=request.strategy_id
            )
        
        # Generate response using QWEN (single model for speed)
        qwen_executor, qwen_error = _load_ollama_executor()
        if not qwen_executor:
            response_text = "AI assistant is currently unavailable. Please try again later."
            notes = ""
        else:
            context = request.context or "No analysis data available. Run an analysis first."
            
            system_prompt = f"""You are a strategic business advisor analyzing competitive intelligence data.

ANALYSIS DATA:
{context}

INSTRUCTIONS:
- Reference specific data points from the analysis
- Provide actionable recommendations based on the data
- Be concise and strategic
- If no data is available, ask user to select an analysis first

Return structured response with:
1. Direct answer to the question
2. Data-backed reasoning
3. Specific action items"""

            try:
                result = qwen_executor._safe_chat(
                    system_prompt,
                    message_text,
                    operation_name="strategy_chat"
                )
                response_text = result.get("content", "I apologize, but I couldn't generate a response. Please try again.")
                
                # Extract structured notes using JSON
                notes_prompt = f"""Extract key insights as JSON:

User Question: {message_text}
AI Response: {response_text}

Return ONLY JSON:
{{
  "key_insight": "one sentence summary",
  "action_items": ["action 1", "action 2"],
  "data_points": ["metric 1", "metric 2"]
}}"""
                
                notes_result = qwen_executor._safe_chat(
                    "Extract structured notes as JSON.",
                    notes_prompt,
                    operation_name="extract_notes"
                )
                
                if notes_result.get("success"):
                    from utils.ollama_json_parser import parse_ollama_json
                    parsed = parse_ollama_json(notes_result.get("content", "{}"))
                    notes = f"""**Insight:** {parsed.get('key_insight', 'N/A')}
**Actions:** {', '.join(parsed.get('action_items', []))}
**Data:** {', '.join(parsed.get('data_points', []))}"""
                else:
                    notes = f"Q: {message_text}\nA: {response_text[:150]}..."
                
            except Exception as e:
                logger.error(f"Qwen chat failed: {e}", exc_info=True)
                response_text = "I encountered an error. Please try rephrasing your question."
                notes = ""
        
        # Save AI response to chat history
        if request.strategy_id:
            strategy_db.save_chat_message(
                user_id=user["user_id"],
                message_type="assistant",
                content=response_text,
                strategy_id=request.strategy_id
            )
        
        return {
            "success": True,
            "message": message_text,
            "user_message": message_text,
            "response": response_text,
            "ai_response": response_text,
            "notes": notes,
            "timestamp": now
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in chat: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/chat/history/{strategy_id}")
def get_chat_history(strategy_id: int, token: str):
    """Get chat history for a strategy"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")

    try:
        return strategy_db.get_chat_history(user["user_id"], strategy_id)
    except Exception as e:
        logger.error(f"Error fetching chat history: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/files/upload")
async def upload_file(token: str, file: UploadFile = File(...)):
    """Upload a file for the authenticated user"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")

    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is required")

    try:
        user_dir = os.path.join("uploads", user["user_id"])
        os.makedirs(user_dir, exist_ok=True)

        file_path = os.path.join(user_dir, file.filename)
        with open(file_path, "wb") as handle:
            handle.write(await file.read())

        return {
            "success": True,
            "filename": file.filename,
            "path": file_path,
            "size": os.path.getsize(file_path),
        }
    except Exception as e:
        logger.error(f"Error uploading file: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/files")
def list_files(token: str):
    """List uploaded files for the authenticated user"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")

    user_dir = os.path.join("uploads", user["user_id"])
    if not os.path.exists(user_dir):
        return []

    try:
        files = []
        for filename in os.listdir(user_dir):
            file_path = os.path.join(user_dir, filename)
            if not os.path.isfile(file_path):
                continue

            files.append(
                {
                    "filename": filename,
                    "size": os.path.getsize(file_path),
                    "created_at": datetime.fromtimestamp(os.path.getctime(file_path)).isoformat(),
                }
            )
        return files
    except Exception as e:
        logger.error(f"Error listing files: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/competitors/discover")
async def discover_competitors(token: str, request: CompetitorDiscoveryRequest):
    """Discover competitor candidates - TEMPORARILY DISABLED"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")

    return {
        "success": False,
        "competitors": [],
        "competitor_count": 0,
        "competitor_csv": "",
        "sources": [],
        "advice": "Competitor discovery is temporarily disabled. Please enter competitor websites manually.",
        "error": "Feature disabled"
    }

# Dashboard Endpoint
@app.get("/api/dashboard/stats")
def get_dashboard_stats(token: str):
    """Get dashboard statistics"""
    user = get_user_from_token(token)
    if not user:
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    try:
        projects = project_db.get_user_projects(user["user_id"])
        analyses = analysis_db.get_user_analyses(user["user_id"])
        strategies = strategy_db.get_user_strategies(user["user_id"])
        
        # Calculate average score from analyses
        average_score = 0.0
        if analyses:
            total_score = sum(a.get("overall_score", 0) for a in analyses)
            average_score = total_score / len(analyses)
        
        return {
            "total_projects": len(projects),
            "total_analyses": len(analyses),
            "average_score": average_score,
            "active_strategies": len(strategies)
        }
    except Exception as e:
        logger.error(f"Error fetching dashboard stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# Health check
@app.get("/health")
def health_check():
    return {"status": "ok"}

if __name__ == "__main__":
    init_users_db()
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
