"""
Project Manager - Manage Multiple Websites/Projects Per User
Allows users to analyze different websites and track them separately

Features:
✅ Create and manage multiple projects (websites)
✅ Run analysis on any website (your own, clients, competitors)
✅ Switch between projects easily
✅ Organize analyses by project
✅ Track project-specific strategies and analyses
✅ Quick access to analyze different websites
"""

import json
import sqlite3
import logging
import os
from datetime import datetime
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ProjectDatabase:
    """Manages project (website) storage and retrieval"""
    
    def __init__(self, db_path: str = "projects.db"):
        self.db_path = db_path
        self._db_timeout_seconds = 30
        self._initialize_database()

    def _get_connection(self, with_row_factory: bool = False) -> sqlite3.Connection:
        """Create a SQLite connection configured for concurrent access."""
        conn = sqlite3.connect(self.db_path, timeout=self._db_timeout_seconds)
        conn.execute("PRAGMA busy_timeout = 30000")
        conn.execute("PRAGMA foreign_keys = ON")
        if with_row_factory:
            conn.row_factory = sqlite3.Row
        return conn

    def _has_unique_index(self, cursor: sqlite3.Cursor, expected_columns: List[str]) -> bool:
        """Check if projects table has a unique index for the exact column list."""
        cursor.execute("PRAGMA index_list(projects)")
        for index_row in cursor.fetchall():
            index_name = index_row[1]
            is_unique = bool(index_row[2])
            if not is_unique:
                continue

            cursor.execute(f"PRAGMA index_info('{index_name}')")
            columns = [col_row[2] for col_row in cursor.fetchall()]
            if columns == expected_columns:
                return True
        return False

    def _migrate_projects_table_if_needed(self, cursor: sqlite3.Cursor):
        """Migrate legacy global URL uniqueness to per-user URL uniqueness."""
        has_legacy_global_unique = self._has_unique_index(cursor, ["website_url"])
        has_user_scoped_unique = self._has_unique_index(cursor, ["user_id", "website_url"])

        if not has_legacy_global_unique and has_user_scoped_unique:
            return

        logger.info("Migrating projects table to per-user URL uniqueness")
        cursor.execute("PRAGMA foreign_keys = OFF")
        cursor.execute("DROP TABLE IF EXISTS projects_new")

        cursor.execute('''
            CREATE TABLE projects_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                project_name TEXT NOT NULL,
                website_url TEXT NOT NULL,
                website_name TEXT,
                description TEXT,
                industry TEXT,
                status TEXT DEFAULT 'active',
                is_owned_by_user INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, website_url)
            )
        ''')

        cursor.execute('''
            INSERT INTO projects_new
            (id, user_id, project_name, website_url, website_name, description, industry, status, is_owned_by_user, created_at, updated_at)
            SELECT id, user_id, project_name, website_url, website_name, description, industry, status, is_owned_by_user, created_at, updated_at
            FROM projects
        ''')

        cursor.execute("DROP TABLE projects")
        cursor.execute("ALTER TABLE projects_new RENAME TO projects")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_projects_user_status_updated ON projects(user_id, status, updated_at DESC)")
        cursor.execute("PRAGMA foreign_keys = ON")
    
    def _initialize_database(self):
        """Create project tables if they don't exist"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()

                # Projects table
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS projects (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        user_id TEXT NOT NULL,
                        project_name TEXT NOT NULL,
                        website_url TEXT NOT NULL,
                        website_name TEXT,
                        description TEXT,
                        industry TEXT,
                        status TEXT DEFAULT 'active',
                        is_owned_by_user INTEGER DEFAULT 0,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(user_id, website_url)
                    )
                ''')

                self._migrate_projects_table_if_needed(cursor)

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

                # Improves concurrent read/write behavior and reduces lock errors.
                cursor.execute("PRAGMA journal_mode = WAL")
                cursor.fetchone()
            logger.info(f"Project database initialized: {self.db_path}")
        except Exception as e:
            logger.error(f"Database initialization error: {e}")
            raise
    
    def create_project(self, user_id: str, project_name: str, website_url: str,
                      website_name: Optional[str] = None, description: Optional[str] = None,
                      industry: Optional[str] = None, is_owned: bool = False) -> int:
        """Create a new project"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()

                cursor.execute('''
                    INSERT INTO projects 
                    (user_id, project_name, website_url, website_name, description, industry, is_owned_by_user)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (user_id, project_name, website_url, website_name or website_url,
                      description, industry, 1 if is_owned else 0))

                project_id = cursor.lastrowid
            
            logger.info(f"Project created: ID={project_id}, User={user_id}, URL={website_url}")
            return project_id
        except sqlite3.IntegrityError:
            logger.warning(f"Project with URL {website_url} already exists for user {user_id}")
            return -1
        except Exception as e:
            logger.error(f"Error creating project: {e}")
            raise
    
    def get_project(self, project_id: int) -> Optional[Dict[str, Any]]:
        """Get a specific project"""
        try:
            with self._get_connection(with_row_factory=True) as conn:
                cursor = conn.cursor()

                cursor.execute('SELECT * FROM projects WHERE id = ?', (project_id,))
                row = cursor.fetchone()

                if not row:
                    return None

                # Get analyses for this project
                cursor.execute('''
                    SELECT * FROM project_analyses WHERE project_id = ? ORDER BY created_at DESC
                ''', (project_id,))
                analyses = [dict(a) for a in cursor.fetchall()]

                # Get notes
                cursor.execute('SELECT * FROM project_notes WHERE project_id = ? ORDER BY created_at DESC', (project_id,))
                notes = [dict(n) for n in cursor.fetchall()]
            
            return {
                'id': row['id'],
                'user_id': row['user_id'],
                'project_name': row['project_name'],
                'website_url': row['website_url'],
                'website_name': row['website_name'],
                'description': row['description'],
                'industry': row['industry'],
                'status': row['status'],
                'is_owned_by_user': bool(row['is_owned_by_user']),
                'created_at': row['created_at'],
                'updated_at': row['updated_at'],
                'analyses': analyses,
                'notes': notes,
                'analysis_count': len(analyses)
            }
        except Exception as e:
            logger.error(f"Error retrieving project: {e}")
            return None
    
    def get_user_projects(self, user_id: str, status: str = 'active') -> List[Dict[str, Any]]:
        """Get all projects for a user"""
        try:
            with self._get_connection(with_row_factory=True) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    SELECT
                        p.*,
                        COUNT(pa.id) AS analysis_count
                    FROM projects p
                    LEFT JOIN project_analyses pa ON pa.project_id = p.id
                    WHERE p.user_id = ? AND p.status = ?
                    GROUP BY p.id
                    ORDER BY p.updated_at DESC
                ''', (user_id, status))
                rows = cursor.fetchall()
            
            projects = []
            for row in rows:
                projects.append({
                    'id': row['id'],
                    'project_name': row['project_name'],
                    'website_url': row['website_url'],
                    'website_name': row['website_name'],
                    'industry': row['industry'],
                    'is_owned_by_user': bool(row['is_owned_by_user']),
                    'created_at': row['created_at'],
                    'updated_at': row['updated_at'],
                    'analysis_count': row['analysis_count']
                })
            
            return projects
        except Exception as e:
            logger.error(f"Error retrieving user projects: {e}")
            return []
    
    def add_analysis_to_project(self, project_id: int, analysis_id: int, 
                               analysis_name: str, competitor_websites: List[str],
                               overall_score: Optional[float] = None) -> bool:
        """Link an analysis to a project"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()

                cursor.execute('''
                    INSERT INTO project_analyses 
                    (project_id, analysis_id, analysis_name, competitor_websites, overall_score)
                    VALUES (?, ?, ?, ?, ?)
                ''', (project_id, analysis_id, analysis_name, json.dumps(competitor_websites), overall_score))
            logger.info(f"Analysis {analysis_id} linked to project {project_id}")
            return True
        except Exception as e:
            logger.error(f"Error adding analysis to project: {e}")
            return False
    
    def add_project_note(self, project_id: int, note_type: str, content: str) -> bool:
        """Add a note to a project"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()

                cursor.execute('''
                    INSERT INTO project_notes (project_id, note_type, content)
                    VALUES (?, ?, ?)
                ''', (project_id, note_type, content))
            return True
        except Exception as e:
            logger.error(f"Error adding note: {e}")
            return False
    
    def update_project(self, project_id: int, updates: Dict[str, Any]) -> bool:
        """Update project details"""
        try:
            with self._get_connection() as conn:
                cursor = conn.cursor()

                set_clause = []
                values = []

                for key, value in updates.items():
                    if key in ['project_name', 'description', 'industry', 'status']:
                        set_clause.append(f'{key} = ?')
                        values.append(value)

                set_clause.append('updated_at = ?')
                values.append(datetime.now().isoformat())
                values.append(project_id)

                query = f"UPDATE projects SET {', '.join(set_clause)} WHERE id = ?"
                cursor.execute(query, values)
            
            logger.info(f"Project updated: ID={project_id}")
            return True
        except Exception as e:
            logger.error(f"Error updating project: {e}")
            return False


class ProjectNavigator:
    """Navigate and manage projects"""
    
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.db = ProjectDatabase()
        self.current_project = None
    
    def create_project_interactive(self) -> Optional[Dict[str, Any]]:
        """Create a new project interactively"""
        print("\n✨ CREATE NEW PROJECT")
        print("="*70)
        
        project_name = input("Project name (e.g., 'TechCart Analysis'): ").strip()
        if not project_name:
            print("❌ Project name required")
            return None
        
        website_url = input("Website URL (e.g., techcart.com or daraz.pk): ").strip()
        if not website_url:
            print("❌ Website URL required")
            return None
        
        # Clean URL
        if not website_url.startswith(('http://', 'https://')):
            website_url = f"https://{website_url}"
        
        website_name = input("Website display name (optional, press Enter to skip): ").strip() or website_url
        
        description = input("Description (optional): ").strip()
        
        industry = input("Industry (e.g., e-commerce, fintech): ").strip()
        
        is_owned = input("Do you own/manage this website? (y/n): ").strip().lower() == 'y'
        
        # Create project
        try:
            project_id = self.db.create_project(
                user_id=self.user_id,
                project_name=project_name,
                website_url=website_url,
                website_name=website_name,
                description=description,
                industry=industry,
                is_owned=is_owned
            )
            
            if project_id > 0:
                print(f"\n✅ Project created successfully!")
                print(f"   Project ID: {project_id}")
                print(f"   Name: {project_name}")
                print(f"   Website: {website_url}")
                
                self.current_project = self.db.get_project(project_id)
                return self.current_project
            else:
                print(f"\n❌ Error: This website already has a project")
                return None
        except Exception as e:
            print(f"❌ Error creating project: {e}")
            return None
    
    def select_project_interactive(self) -> bool:
        """Select a project to work with"""
        projects = self.db.get_user_projects(self.user_id)
        
        if not projects:
            print("\n❌ No projects found. Create one first!")
            return False
        
        print("\n📁 YOUR PROJECTS:")
        print("="*80)
        
        for i, proj in enumerate(projects, 1):
            owned_label = "✓ OWNED" if proj['is_owned_by_user'] else "○ OTHER"
            print(f"\n{i}. {proj['project_name']}")
            print(f"   URL: {proj['website_url']}")
            print(f"   Type: {owned_label}")
            print(f"   Industry: {proj['industry'] or 'N/A'}")
            print(f"   Analyses: {proj['analysis_count']}")
            print(f"   Last Updated: {proj['updated_at']}")
        
        print("\n" + "-"*80)
        choice = input(f"Select project (1-{len(projects)}) or '0' to cancel: ").strip()
        
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(projects):
                project_id = projects[idx]['id']
                self.current_project = self.db.get_project(project_id)
                print(f"\n✅ Project selected: {self.current_project['project_name']}")
                return True
            elif choice == "0":
                return False
        except (ValueError, IndexError):
            pass
        
        print("❌ Invalid selection")
        return False
    
    def show_project_summary(self) -> None:
        """Display current project summary"""
        if not self.current_project:
            print("❌ No project selected")
            return
        
        proj = self.current_project
        owned_label = "✓ OWNED BY YOU" if proj['is_owned_by_user'] else "○ OTHER WEBSITE"
        
        print("\n" + "="*70)
        print("📊 PROJECT SUMMARY")
        print("="*70)
        print(f"\n📝 Name: {proj['project_name']}")
        print(f"🌐 Website: {proj['website_url']}")
        print(f"📌 Type: {owned_label}")
        print(f"📂 Industry: {proj['industry'] or 'Not specified'}")
        print(f"💬 Description: {proj['description'] or 'No description'}")
        print(f"📊 Analyses: {proj['analysis_count']}")
        print(f"📅 Created: {proj['created_at']}")
        
        if proj['analyses']:
            print(f"\n🔍 RECENT ANALYSES:")
            for analysis in proj['analyses'][:5]:
                competitors = json.loads(analysis['competitor_websites'])
                score = f"{analysis['overall_score']:.1f}/10" if analysis['overall_score'] else "N/A"
                print(f"   • {analysis['analysis_name']} vs {', '.join(competitors[:2])}... (Score: {score})")
        
        if proj['notes']:
            print(f"\n📋 NOTES:")
            for note in proj['notes'][:3]:
                print(f"   • [{note['note_type']}] {note['content'][:60]}...")
        
        print("\n" + "="*70)
    
    def add_project_note(self, note_type: str, content: str) -> bool:
        """Add a note to current project"""
        if not self.current_project:
            print("❌ No project selected")
            return False
        
        return self.db.add_project_note(self.current_project['id'], note_type, content)


class ProjectManager:
    """Main project management interface"""
    
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.navigator = ProjectNavigator(user_id)
        self.db = ProjectDatabase()
    
    def main_menu(self):
        """Main menu for project management"""
        while True:
            print("\n" + "="*70)
            print("📁 PROJECT MANAGER")
            print("="*70)
            print("\n[1] Create New Project")
            print("[2] Select Project")
            print("[3] View All Projects")
            print("[4] View Current Project")
            print("[5] Add Note to Current Project")
            print("[6] Run Analysis on Current Project")
            print("[7] View Project Analyses")
            print("[8] Delete Project")
            print("[0] Exit")
            
            choice = input("\nChoice: ").strip()
            
            if choice == "1":
                self.navigator.create_project_interactive()
            elif choice == "2":
                if self.navigator.select_project_interactive():
                    self.navigator.show_project_summary()
            elif choice == "3":
                self._show_all_projects()
            elif choice == "4":
                self.navigator.show_project_summary()
            elif choice == "5":
                self._add_note()
            elif choice == "6":
                self._run_analysis()
            elif choice == "7":
                self._show_project_analyses()
            elif choice == "8":
                self._delete_project()
            elif choice == "0":
                print("\n✅ Closing Project Manager")
                break
            else:
                print("❌ Invalid choice")
    
    def _show_all_projects(self):
        """Show all projects for user"""
        projects = self.db.get_user_projects(self.user_id)
        
        if not projects:
            print("\n📭 No projects found. Create one to get started!")
            return
        
        print("\n📋 ALL PROJECTS:")
        print("-"*100)
        print(f"{'#':<3} {'Name':<25} {'Website':<25} {'Type':<12} {'Analyses':<10} {'Updated':<20}")
        print("-"*100)
        
        for i, proj in enumerate(projects, 1):
            ptype = "OWNED" if proj['is_owned_by_user'] else "OTHER"
            print(f"{i:<3} {proj['project_name']:<25} {proj['website_url']:<25} {ptype:<12} "
                  f"{proj['analysis_count']:<10} {proj['updated_at'][:19]:<20}")
    
    def _add_note(self):
        """Add note to current project"""
        if not self.navigator.current_project:
            print("❌ No project selected. Use [2] Select Project first")
            return
        
        print(f"\n📝 Adding note to: {self.navigator.current_project['project_name']}")
        note_type = input("Note type (strategy/observation/todo/other): ").strip() or "observation"
        content = input("Note content: ").strip()
        
        if content and self.navigator.add_project_note(note_type, content):
            print("✅ Note added successfully")
        else:
            print("❌ Failed to add note")
    
    def _run_analysis(self):
        """Guide user to run analysis on current project"""
        if not self.navigator.current_project:
            print("❌ No project selected")
            return
        
        proj = self.navigator.current_project
        
        print(f"\n🔍 RUNNING ANALYSIS ON: {proj['project_name']}")
        print("="*70)
        print(f"Website: {proj['website_url']}")
        print(f"Industry: {proj['industry'] or 'N/A'}")
        print("\n💡 Next steps:")
        print("1. Go to: python Competitive_Analysis.py")
        print(f"2. Enter your website: {proj['website_url']}")
        print("3. Enter competitor websites")
        print("4. System will save analysis linked to this project")
        print("\nAfter analysis is complete, reload this Project Manager")
        print("to see the new analysis added to this project!")
    
    def _show_project_analyses(self):
        """Show analyses for current project"""
        if not self.navigator.current_project:
            print("❌ No project selected")
            return
        
        proj = self.navigator.current_project
        analyses = proj.get('analyses', [])
        
        if not analyses:
            print(f"\n📭 No analyses yet for {proj['project_name']}")
            print("Run 'python Competitive_Analysis.py' to add analyses")
            return
        
        print(f"\n🔍 ANALYSES FOR: {proj['project_name']}")
        print("-"*100)
        print(f"{'#':<3} {'Analysis Name':<30} {'Competitors':<40} {'Score':<10} {'Date':<20}")
        print("-"*100)
        
        for i, analysis in enumerate(analyses, 1):
            competitors = json.loads(analysis['competitor_websites'])
            comp_str = ", ".join(competitors[:2])
            if len(competitors) > 2:
                comp_str += f" +{len(competitors)-2}"
            score = f"{analysis['overall_score']:.1f}" if analysis['overall_score'] else "N/A"
            print(f"{i:<3} {analysis['analysis_name']:<30} {comp_str:<40} {score:<10} {analysis['created_at'][:19]:<20}")
    
    def _delete_project(self):
        """Delete a project (archive it)"""
        if not self.navigator.current_project:
            print("❌ No project selected")
            return
        
        proj = self.navigator.current_project
        confirm = input(f"\nAre you sure you want to archive '{proj['project_name']}'? (y/n): ").strip().lower()
        
        if confirm == 'y':
            if self.db.update_project(proj['id'], {'status': 'archived'}):
                print("✅ Project archived")
                self.navigator.current_project = None
            else:
                print("❌ Failed to archive project")


def main():
    """Main entry point"""
    print("\n" + "="*70)
    print("📁 PROJECT MANAGER - MANAGE YOUR WEBSITES")
    print("="*70)
    
    user_id = input("\nEnter your user ID: ").strip() or "user_001"
    
    manager = ProjectManager(user_id)
    manager.main_menu()


if __name__ == "__main__":
    main()
