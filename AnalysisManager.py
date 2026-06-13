"""
Analysis Manager - Track Multiple Competitive Analysis Reports
Allows users to run analyses on multiple website combinations and navigate between them easily

Features:
✅ Store multiple analysis runs per user
✅ Track analysis metadata (websites, date, status, insights)
✅ Navigate between different analyses
✅ Compare insights across analyses
✅ Archive old analyses
✅ Quick access to recent analyses
"""

import json
import sqlite3
import logging
import os
import shutil
from datetime import datetime
from typing import Dict, List, Any, Optional
from pathlib import Path

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class AnalysisDatabase:
    """Manages analysis history and metadata"""
    
    def __init__(self, db_path: str = "analysis_history.db"):
        self.db_path = db_path
        self._initialize_database()
    
    def _initialize_database(self):
        """Create analysis tables if they don't exist"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Analysis runs table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS analysis_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    analysis_name TEXT NOT NULL,
                    your_website TEXT NOT NULL,
                    competitor_websites TEXT NOT NULL,
                    report_directory TEXT NOT NULL,
                    status TEXT DEFAULT 'completed',
                    progress INTEGER DEFAULT 100,
                    overall_score REAL,
                    top_threat TEXT,
                    top_opportunity TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    notes TEXT
                )
            ''')
            cursor.execute("PRAGMA table_info(analysis_runs)")
            columns = {row[1] for row in cursor.fetchall()}
            if 'progress' not in columns:
                cursor.execute("ALTER TABLE analysis_runs ADD COLUMN progress INTEGER DEFAULT 100")
            if 'full_report' not in columns:
                cursor.execute("ALTER TABLE analysis_runs ADD COLUMN full_report TEXT")
            
            # Analysis websites comparison table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS website_comparisons (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    analysis_id INTEGER NOT NULL,
                    website TEXT NOT NULL,
                    score REAL,
                    rank INTEGER,
                    features_score REAL,
                    ux_score REAL,
                    content_score REAL,
                    performance_score REAL,
                    seo_score REAL,
                    mobile_score REAL,
                    messaging_score REAL,
                    experience_score REAL,
                    FOREIGN KEY (analysis_id) REFERENCES analysis_runs (id)
                )
            ''')
            
            # Analysis insights table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS analysis_insights (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    analysis_id INTEGER NOT NULL,
                    insight_type TEXT,
                    title TEXT NOT NULL,
                    description TEXT,
                    priority TEXT,
                    related_website TEXT,
                    FOREIGN KEY (analysis_id) REFERENCES analysis_runs (id)
                )
            ''')
            
            conn.commit()
            conn.close()
            logger.info(f"Analysis database initialized: {self.db_path}")
        except Exception as e:
            logger.error(f"Database initialization error: {e}")
            raise
    
    def save_analysis(self, user_id: str, analysis_name: str, your_website: str,
                      competitor_websites: List[str], report_directory: str,
                      status: str = 'completed', progress: int = 100,
                      overall_score: Optional[float] = None,
                      top_threat: Optional[str] = None,
                      top_opportunity: Optional[str] = None,
                      notes: Optional[str] = None) -> int:
        """Save analysis metadata"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO analysis_runs 
                (user_id, analysis_name, your_website, competitor_websites, 
                 report_directory, status, progress, overall_score, top_threat, top_opportunity, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                user_id, analysis_name, your_website,
                json.dumps(competitor_websites), report_directory,
                status, progress,
                overall_score, top_threat, top_opportunity, notes
            ))
            
            analysis_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            logger.info(f"Analysis saved: ID={analysis_id}, User={user_id}")
            return analysis_id
        except Exception as e:
            logger.error(f"Error saving analysis: {e}")
            raise
    
    def get_analysis(self, analysis_id: int) -> Optional[Dict[str, Any]]:
        """Get a specific analysis"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM analysis_runs WHERE id = ?', (analysis_id,))
            row = cursor.fetchone()
            
            if not row:
                conn.close()
                return None
            
            # Get websites in this analysis
            cursor.execute('SELECT * FROM website_comparisons WHERE analysis_id = ? ORDER BY rank', (analysis_id,))
            websites = [dict(w) for w in cursor.fetchall()]
            
            # Get insights
            cursor.execute('SELECT * FROM analysis_insights WHERE analysis_id = ?', (analysis_id,))
            insights = [dict(i) for i in cursor.fetchall()]
            
            conn.close()
            
            return {
                'id': row['id'],
                'user_id': row['user_id'],
                'analysis_name': row['analysis_name'],
                'your_website': row['your_website'],
                'competitor_websites': json.loads(row['competitor_websites']),
                'report_directory': row['report_directory'],
                'status': row['status'],
                'progress': row['progress'] if 'progress' in row.keys() else 100,
                'overall_score': row['overall_score'],
                'top_threat': row['top_threat'],
                'top_opportunity': row['top_opportunity'],
                'created_at': row['created_at'],
                'updated_at': row['updated_at'],
                'notes': row['notes'],
                'websites': websites,
                'insights': insights,
                'full_report': json.loads(row['full_report']) if row['full_report'] else None
            }
        except Exception as e:
            logger.error(f"Error retrieving analysis: {e}")
            return None
    
    def delete_analysis(self, analysis_id: int) -> bool:
        """Delete an analysis and all related data"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Delete insights
            cursor.execute('DELETE FROM analysis_insights WHERE analysis_id = ?', (analysis_id,))
            
            # Delete website comparisons if exists
            try:
                cursor.execute('DELETE FROM website_comparisons WHERE analysis_id = ?', (analysis_id,))
            except:
                pass
            
            # Delete analysis
            cursor.execute('DELETE FROM analysis_runs WHERE id = ?', (analysis_id,))
            
            conn.commit()
            conn.close()
            logger.info(f"Deleted analysis {analysis_id}")
            return True
        except Exception as e:
            logger.error(f"Error deleting analysis: {e}")
            return False
    
    def get_user_analyses(self, user_id: str, limit: int = 50, status: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get all analyses for a user"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            if status:
                cursor.execute('''
                    SELECT * FROM analysis_runs 
                    WHERE user_id = ? AND status = ?
                    ORDER BY created_at DESC LIMIT ?
                ''', (user_id, status, limit))
            else:
                cursor.execute('''
                    SELECT * FROM analysis_runs 
                    WHERE user_id = ?
                    ORDER BY created_at DESC LIMIT ?
                ''', (user_id, limit))
            
            rows = cursor.fetchall()
            conn.close()
            
            analyses = []
            for row in rows:
                analyses.append({
                    'id': row['id'],
                    'analysis_name': row['analysis_name'],
                    'your_website': row['your_website'],
                    'competitor_websites': json.loads(row['competitor_websites']),
                    'status': row['status'],
                    'progress': row['progress'] if 'progress' in row.keys() else 100,
                    'overall_score': row['overall_score'],
                    'created_at': row['created_at'],
                    'top_threat': row['top_threat'],
                    'top_opportunity': row['top_opportunity']
                })
            
            return analyses
        except Exception as e:
            logger.error(f"Error retrieving user analyses: {e}")
            return []
            return []
    
    def save_website_comparison(self, analysis_id: int, website: str, 
                               score: float, rank: int, dimensions: Dict[str, float]) -> bool:
        """Save website comparison scores"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO website_comparisons 
                (analysis_id, website, score, rank, features_score, ux_score, 
                 content_score, performance_score, seo_score, mobile_score, 
                 messaging_score, experience_score)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                analysis_id, website, score, rank,
                dimensions.get('features_functionality', 0),
                dimensions.get('ux_design', 0),
                dimensions.get('content_quality', 0),
                dimensions.get('performance', 0),
                dimensions.get('seo', 0),
                dimensions.get('mobile_experience', 0),
                dimensions.get('messaging_branding', 0),
                dimensions.get('customer_experience', 0)
            ))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            logger.error(f"Error saving website comparison: {e}")
            return False
    
    def save_insight(self, analysis_id: int, insight_type: str, title: str,
                    description: str, priority: str, related_website: Optional[str] = None) -> bool:
        """Save analysis insight"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO analysis_insights 
                (analysis_id, insight_type, title, description, priority, related_website)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (analysis_id, insight_type, title, description, priority, related_website))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            logger.error(f"Error saving insight: {e}")
            return False
    
    def update_analysis(self, analysis_id: int, updates: Dict[str, Any]) -> bool:
        """Update analysis metadata"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            set_clause = []
            values = []
            
            for key, value in updates.items():
                if key in ['analysis_name', 'status', 'notes', 'overall_score', 'top_threat', 'top_opportunity']:
                    set_clause.append(f'{key} = ?')
                    values.append(value)
                if key == 'progress':
                    set_clause.append('progress = ?')
                    values.append(value)
                if key == 'full_report':
                    set_clause.append('full_report = ?')
                    values.append(json.dumps(value) if not isinstance(value, str) else value)
            
            set_clause.append('updated_at = ?')
            values.append(datetime.now().isoformat())
            values.append(analysis_id)
            
            query = f"UPDATE analysis_runs SET {', '.join(set_clause)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()
            conn.close()
            
            logger.info(f"Analysis updated: ID={analysis_id}")
            return True
        except Exception as e:
            logger.error(f"Error updating analysis: {e}")
            return False


class ReportManager:
    """Manages report files for multiple analyses"""
    
    def __init__(self, base_dir: str = "analysis_reports"):
        self.base_dir = base_dir
        self._ensure_directory()
    
    def _ensure_directory(self):
        """Create base directory if it doesn't exist"""
        if not os.path.exists(self.base_dir):
            os.makedirs(self.base_dir)
    
    def create_analysis_directory(self, user_id: str, analysis_name: str) -> str:
        """Create a new directory for an analysis"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            dir_name = f"{user_id}_{analysis_name}_{timestamp}".replace(" ", "_")
            dir_path = os.path.join(self.base_dir, dir_name)
            
            os.makedirs(dir_path, exist_ok=True)
            logger.info(f"Created analysis directory: {dir_path}")
            return dir_path
        except Exception as e:
            logger.error(f"Error creating directory: {e}")
            raise
    
    def copy_report_to_analysis(self, analysis_dir: str, from_dir: str = "result") -> bool:
        """Copy latest report files to analysis directory"""
        try:
            if not os.path.exists(from_dir):
                logger.warning(f"Source directory not found: {from_dir}")
                return False
            
            for file in os.listdir(from_dir):
                if file.endswith('.json') or file.endswith('.txt'):
                    src = os.path.join(from_dir, file)
                    dst = os.path.join(analysis_dir, file)
                    shutil.copy2(src, dst)
            
            logger.info(f"Report files copied to {analysis_dir}")
            return True
        except Exception as e:
            logger.error(f"Error copying report: {e}")
            return False
    
    def load_report_from_analysis(self, analysis_dir: str) -> Optional[Dict[str, Any]]:
        """Load report from a specific analysis directory"""
        try:
            report_data = {}
            
            # Try to load various report files
            report_files = {
                'competitive_analysis': 'competitive_analysis.json',
                'nlp_reports': 'nlp_reports.json',
                'import_cards': 'import_cards.json',
                'full_analysis': 'full_analysis.json'
            }
            
            for key, filename in report_files.items():
                file_path = os.path.join(analysis_dir, filename)
                if os.path.exists(file_path):
                    with open(file_path, 'r') as f:
                        report_data[key] = json.load(f)
            
            if report_data:
                logger.info(f"Report loaded from {analysis_dir}")
                return report_data
            else:
                logger.warning(f"No report files found in {analysis_dir}")
                return None
        except Exception as e:
            logger.error(f"Error loading report: {e}")
            return None
    
    def list_analyses(self, user_id: str) -> List[Dict[str, str]]:
        """List all analysis directories for a user"""
        try:
            analyses = []
            
            if os.path.exists(self.base_dir):
                for dir_name in os.listdir(self.base_dir):
                    if dir_name.startswith(user_id):
                        dir_path = os.path.join(self.base_dir, dir_name)
                        if os.path.isdir(dir_path):
                            analyses.append({
                                'name': dir_name,
                                'path': dir_path,
                                'modified': datetime.fromtimestamp(
                                    os.path.getmtime(dir_path)
                                ).isoformat()
                            })
            
            # Sort by modification time (newest first)
            analyses.sort(key=lambda x: x['modified'], reverse=True)
            return analyses
        except Exception as e:
            logger.error(f"Error listing analyses: {e}")
            return []


class AnalysisNavigator:
    """Navigate between multiple analyses"""
    
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.db = AnalysisDatabase()
        self.report_manager = ReportManager()
        self.current_analysis = None
        self.current_report = None
    
    def select_analysis_interactive(self) -> bool:
        """Interactive analysis selection"""
        analyses = self.db.get_user_analyses(self.user_id)
        
        if not analyses:
            print("\n❌ No analyses found for this user")
            return False
        
        print("\n📊 YOUR ANALYSES:")
        print("="*80)
        
        for i, analysis in enumerate(analyses, 1):
            competitors = ", ".join(analysis['competitor_websites'][:2])
            if len(analysis['competitor_websites']) > 2:
                competitors += f" +{len(analysis['competitor_websites'])-2} more"
            
            print(f"\n{i}. {analysis['analysis_name']}")
            print(f"   Your Site: {analysis['your_website']}")
            print(f"   Competitors: {competitors}")
            print(f"   Status: {analysis['status']}")
            print(f"   Score: {analysis['overall_score'] or 'N/A'}")
            print(f"   Created: {analysis['created_at']}")
        
        print("\n" + "-"*80)
        choice = input(f"Select analysis (1-{len(analyses)}) or '0' to cancel: ").strip()
        
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(analyses):
                analysis_id = analyses[idx]['id']
                self.current_analysis = self.db.get_analysis(analysis_id)
                
                # Load the report from the stored directory
                if self.current_analysis:
                    report_dir = self.current_analysis['report_directory']
                    self.current_report = self.report_manager.load_report_from_analysis(report_dir)
                    
                    print(f"\n✅ Analysis loaded: {self.current_analysis['analysis_name']}")
                    return True
            elif choice == "0":
                return False
        except (ValueError, IndexError):
            pass
        
        print("❌ Invalid selection")
        return False
    
    def get_current_analysis_summary(self) -> str:
        """Get summary of current analysis"""
        if not self.current_analysis:
            return "No analysis selected"
        
        analysis = self.current_analysis
        summary = f"""
╔════════════════════════════════════════════════════════════════════╗
║                    ANALYSIS SUMMARY
╠════════════════════════════════════════════════════════════════════╣
║ Name: {analysis['analysis_name']:<58}║
║ Your Site: {analysis['your_website']:<53}║
║ Created: {analysis['created_at']:<57}║
╠════════════════════════════════════════════════════════════════════╣
║ COMPETITORS ({len(analysis['competitor_websites'])})                                            ║
"""
        for comp in analysis['competitor_websites']:
            summary += f"║  • {comp:<65}║\n"
        
        if analysis['overall_score']:
            summary += f"║ Overall Score: {analysis['overall_score']:.1f}/10{' '*39}║\n"
        
        if analysis['top_threat']:
            summary += f"║ Top Threat: {analysis['top_threat'][:53]:<53}║\n"
        
        if analysis['top_opportunity']:
            summary += f"║ Top Opportunity: {analysis['top_opportunity'][:48]:<48}║\n"
        
        summary += "╚════════════════════════════════════════════════════════════════════╝"
        return summary
    
    def compare_analyses(self) -> None:
        """Compare multiple analyses side by side"""
        analyses = self.db.get_user_analyses(self.user_id, limit=10)
        
        if len(analyses) < 2:
            print("❌ Need at least 2 analyses to compare")
            return
        
        print("\n📊 ANALYSIS COMPARISON:")
        print("="*100)
        print(f"{'Analysis':<30} {'Your Site':<20} {'Competitors':<20} {'Score':<10} {'Date':<20}")
        print("-"*100)
        
        for a in analyses[:5]:
            competitors_count = len(a['competitor_websites'])
            score_str = f"{a['overall_score']:.1f}" if a['overall_score'] else "N/A"
            print(f"{a['analysis_name']:<30} {a['your_website']:<20} {str(competitors_count):<20} {score_str:<10} {a['created_at']:<20}")
        
        print("\nThis helps you track how your competitive position changes over time!")
    
    def get_website_rank(self) -> None:
        """Show website rankings from analysis"""
        if not self.current_analysis:
            print("❌ No analysis selected")
            return
        
        websites = self.current_analysis.get('websites', [])
        if not websites:
            print("❌ No website rankings found in this analysis")
            return
        
        print("\n🏆 WEBSITE RANKINGS:")
        print("-"*80)
        print(f"{'Rank':<5} {'Website':<25} {'Score':<8} {'Features':<10} {'UX':<10} {'Mobile':<10}")
        print("-"*80)
        
        for w in sorted(websites, key=lambda x: x.get('rank', 999)):
            print(f"{w.get('rank', 'N/A'):<5} {w.get('website', 'N/A'):<25} "
                  f"{w.get('score', 'N/A'):<8} {w.get('features_score', 'N/A'):<10} "
                  f"{w.get('ux_score', 'N/A'):<10} {w.get('mobile_score', 'N/A'):<10}")
    
    def get_key_insights(self) -> str:
        """Get key insights from current analysis"""
        if not self.current_analysis:
            return "No analysis selected"
        
        analysis = self.current_analysis
        insights = analysis.get('insights', [])
        
        if not insights and self.current_report:
            # Generate from report data
            summary = "\n📌 KEY INSIGHTS (from report):\n"
            
            if 'import_cards' in self.current_report:
                cards = self.current_report['import_cards']
                if isinstance(cards, list):
                    for card in cards[:5]:
                        if isinstance(card, dict):
                            summary += f"\n• [{card.get('type', 'insight').upper()}] {card.get('title', 'No title')}\n"
                            if 'description' in card:
                                summary += f"  {card['description']}\n"
            
            return summary
        
        if not insights:
            return "No insights available"
        
        summary = "\n📌 KEY INSIGHTS:\n"
        
        # Group by type
        by_type = {}
        for insight in insights:
            itype = insight.get('insight_type', 'other')
            if itype not in by_type:
                by_type[itype] = []
            by_type[itype].append(insight)
        
        for itype, items in by_type.items():
            summary += f"\n{itype.upper()}:\n"
            for item in items[:3]:
                summary += f"  • {item.get('title', 'No title')}\n"
        
        return summary


class AnalysisHistoryViewer:
    """View and manage analysis history"""
    
    def __init__(self, user_id: str):
        self.user_id = user_id
        self.db = AnalysisDatabase()
        self.navigator = AnalysisNavigator(user_id)
    
    def view_history(self):
        """View analysis history in interactive mode"""
        while True:
            analyses = self.db.get_user_analyses(self.user_id)
            
            if not analyses:
                print("\n❌ No analyses yet. Run Competitive_Analysis.py first!")
                break
            
            print("\n" + "="*80)
            print("📚 ANALYSIS HISTORY")
            print("="*80)
            print("\n[1] View all analyses")
            print("[2] Select analysis to view details")
            print("[3] Compare analyses")
            print("[4] Search analyses")
            print("[0] Back to main menu")
            
            choice = input("\nChoice: ").strip()
            
            if choice == "1":
                self._show_all_analyses(analyses)
            elif choice == "2":
                if self.navigator.select_analysis_interactive():
                    self._show_analysis_details()
            elif choice == "3":
                self.navigator.compare_analyses()
            elif choice == "4":
                self._search_analyses()
            elif choice == "0":
                break
            else:
                print("❌ Invalid choice")
    
    def _show_all_analyses(self, analyses: List[Dict]):
        """Show all analyses in table format"""
        print("\n📋 ALL ANALYSES:")
        print("-"*100)
        print(f"{'ID':<5} {'Name':<25} {'Your Site':<20} {'Competitors':<15} {'Score':<8} {'Date':<20}")
        print("-"*100)
        
        for a in analyses:
            comp_count = len(a.get('competitor_websites', []))
            score = f"{a.get('overall_score', 0):.1f}" if a.get('overall_score') else "N/A"
            print(f"{a.get('id', 'N/A'):<5} {a['analysis_name']:<25} {a['your_website']:<20} "
                  f"{str(comp_count):<15} {score:<8} {a['created_at'][:19]:<20}")
    
    def _show_analysis_details(self):
        """Show detailed view of selected analysis"""
        print(self.navigator.get_current_analysis_summary())
        print(self.navigator.get_key_insights())
        self.navigator.get_website_rank()
    
    def _search_analyses(self):
        """Search analyses by name or website"""
        keyword = input("Search keyword (site/name): ").strip().lower()
        
        analyses = self.db.get_user_analyses(self.user_id)
        results = []
        
        for a in analyses:
            if (keyword in a['analysis_name'].lower() or
                keyword in a['your_website'].lower() or
                any(keyword in c.lower() for c in a.get('competitor_websites', []))):
                results.append(a)
        
        if not results:
            print("❌ No matching analyses found")
            return
        
        print(f"\n✅ Found {len(results)} matching analyses:")
        self._show_all_analyses(results)


def main():
    """Demo: Show analysis history navigation"""
    print("\n" + "="*80)
    print("📊 ANALYSIS HISTORY NAVIGATOR")
    print("="*80)
    
    user_id = input("\nEnter your user ID: ").strip() or "user_001"
    
    viewer = AnalysisHistoryViewer(user_id)
    viewer.view_history()
    
    print("\n✅ Analysis history viewer closed")


if __name__ == "__main__":
    main()
