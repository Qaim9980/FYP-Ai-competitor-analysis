"""
Analysis Worker - Runs competitive analysis in separate process
Writes progress to analysis.log for real-time tracking
"""

import sys
import json
import logging
from datetime import datetime
from pathlib import Path

# Configure logging to file
log_file = Path(__file__).parent / "analysis.log"

# Clear log file on start
with open(log_file, 'w') as f:
    f.write(f"[{datetime.now().isoformat()}] Analysis worker started\n")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


def update_progress(analysis_id: int, progress: int, status: str, message: str):
    """Write progress update to log and database"""
    logger.info(f"[PROGRESS] Analysis {analysis_id}: {progress}% - {status} - {message}")
    
    # Update database
    try:
        from AnalysisManager import AnalysisDatabase
        db = AnalysisDatabase("analysis_history.db")
        db.update_analysis(analysis_id, {"progress": progress, "status": status})
    except Exception as e:
        logger.error(f"Failed to update database: {e}")


def run_analysis(analysis_id: int, user_id: str, your_website: str, competitor_websites: list):
    """Execute competitive analysis with progress tracking"""
    try:
        update_progress(analysis_id, 0, "running", "Starting analysis")
        
        # Import analysis modules
        from Competitive_Analysis import CompetitiveComparison
        from AnalysisManager import AnalysisDatabase
        
        db = AnalysisDatabase("analysis_history.db")
        
        update_progress(analysis_id, 10, "running", "Initializing analyzer")
        
        # Create comparison engine
        comparison = CompetitiveComparison(user_id=user_id)
        
        update_progress(analysis_id, 20, "running", f"Scraping {your_website}")
        
        # Run comparison
        comparison_result = comparison.compare_websites(
            your_site=your_website,
            competitor_sites=competitor_websites[:5]
        )
        
        update_progress(analysis_id, 70, "running", "Processing results")
        
        # Extract insights
        raw_score = comparison_result.get("your_overall_score", 70.0)
        overall_score = float(raw_score)
        top_threat = comparison_result.get("top_threat", "Competitive pressure")
        top_opportunity = comparison_result.get("top_opportunity", "Market differentiation")
        
        update_progress(analysis_id, 85, "running", "Saving insights")
        
        # Save recommendations as insights
        for rec in comparison_result.get("strategic_recommendations", [])[:5]:
            if isinstance(rec, dict):
                db.save_insight(
                    analysis_id=analysis_id,
                    insight_type="recommendation",
                    title=rec.get("action", "Strategic action")[:200],
                    description=f"Priority: {rec.get('priority','')} | Impact: {rec.get('expected_impact','')}",
                    priority="high" if rec.get("priority") == "P1" else "medium",
                    related_website=None
                )
        
        # Save weaknesses
        for weakness in comparison_result.get("critical_weaknesses", [])[:3]:
            if isinstance(weakness, dict):
                db.save_insight(
                    analysis_id=analysis_id,
                    insight_type="weakness",
                    title=f"Gap: {weakness.get('dimension', 'Unknown')}",
                    description=weakness.get("why_losing", ""),
                    priority="high",
                    related_website=None
                )
        
        update_progress(analysis_id, 95, "running", "Finalizing report")
        
        # Save final results
        db.update_analysis(analysis_id, {
            "progress": 100,
            "status": "completed",
            "overall_score": overall_score,
            "top_threat": top_threat,
            "top_opportunity": top_opportunity,
            "full_report": comparison_result
        })
        
        update_progress(analysis_id, 100, "completed", "Analysis complete")
        logger.info(f"✅ Analysis {analysis_id} completed successfully")
        
        return {"success": True, "analysis_id": analysis_id}
        
    except Exception as e:
        logger.error(f"❌ Analysis {analysis_id} failed: {e}", exc_info=True)
        update_progress(analysis_id, 0, "failed", f"Error: {str(e)}")
        
        try:
            from AnalysisManager import AnalysisDatabase
            db = AnalysisDatabase("analysis_history.db")
            db.update_analysis(analysis_id, {"status": "failed", "progress": 0})
        except:
            pass
        
        return {"success": False, "error": str(e)}


if __name__ == "__main__":
    # Parse command line arguments
    if len(sys.argv) < 5:
        print("Usage: python analysis_worker.py <analysis_id> <user_id> <your_website> <competitor_websites_json>")
        sys.exit(1)
    
    analysis_id = int(sys.argv[1])
    user_id = sys.argv[2]
    your_website = sys.argv[3]
    competitor_websites = json.loads(sys.argv[4])
    
    logger.info(f"Starting analysis {analysis_id} for user {user_id}")
    logger.info(f"Your site: {your_website}")
    logger.info(f"Competitors: {competitor_websites}")
    
    result = run_analysis(analysis_id, user_id, your_website, competitor_websites)
    
    if result["success"]:
        logger.info("Worker completed successfully")
        sys.exit(0)
    else:
        logger.error(f"Worker failed: {result.get('error')}")
        sys.exit(1)
