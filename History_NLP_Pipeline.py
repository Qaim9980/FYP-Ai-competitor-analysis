"""
History + NLP + Import Cards Pipeline
Stores competitive analysis history, generates NLP reports, creates import cards, feeds to Ollama
"""

import json
import sqlite3
import logging
from datetime import datetime
from typing import Dict, List, Any
import re
import importlib.util

# Load Ollama executor
spec = importlib.util.spec_from_file_location(
    "ollama_chat_model", 
    "D:\\FYP\\fyp v3 by hand\\ollama chat model.py"
)
ollama_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ollama_module)
OllamaProjectExecutor = ollama_module.OllamaProjectExecutor

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


class HistoryManager:
    """Store and retrieve competitive analysis history"""
    
    def __init__(self, db_path: str = "competitive_history.db"):
        self.db_path = db_path
        self.init_db()
    
    def init_db(self):
        """Create tables if not exist"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # History table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS analysis_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                your_website TEXT NOT NULL,
                competitor_websites TEXT NOT NULL,
                analysis_results TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                analysis_type TEXT DEFAULT 'competitive_benchmarking'
            )
        ''')
        
        # NLP reports table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS nlp_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                analysis_id INTEGER,
                website_url TEXT NOT NULL,
                nlp_data TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(analysis_id) REFERENCES analysis_history(id)
            )
        ''')
        
        # Import cards table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS import_cards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nlp_report_id INTEGER,
                card_data TEXT NOT NULL,
                card_type TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(nlp_report_id) REFERENCES nlp_reports(id)
            )
        ''')
        
        conn.commit()
        conn.close()
        logger.info(f"Database initialized: {self.db_path}")
    
    def save_analysis(self, user_id: str, your_website: str, competitor_websites: List[str], 
                     analysis_results: Dict[str, Any]) -> int:
        """Save analysis to history"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO analysis_history (user_id, your_website, competitor_websites, analysis_results)
            VALUES (?, ?, ?, ?)
        ''', (user_id, your_website, json.dumps(competitor_websites), json.dumps(analysis_results)))
        
        analysis_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        logger.info(f"[{user_id}] Analysis saved to history with ID: {analysis_id}")
        return analysis_id
    
    def get_analysis(self, analysis_id: int) -> Dict[str, Any]:
        """Retrieve specific analysis from history"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM analysis_history WHERE id = ?', (analysis_id,))
        row = cursor.fetchone()
        conn.close()
        
        if row:
            return {
                'id': row[0],
                'user_id': row[1],
                'your_website': row[2],
                'competitor_websites': json.loads(row[3]),
                'analysis_results': json.loads(row[4]),
                'created_at': row[5],
                'analysis_type': row[6]
            }
        return None
    
    def get_user_history(self, user_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Get all analyses for a user"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT id, your_website, competitor_websites, created_at, analysis_type
            FROM analysis_history
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT ?
        ''', (user_id, limit))
        
        rows = cursor.fetchall()
        conn.close()
        
        results = []
        for row in rows:
            results.append({
                'id': row[0],
                'your_website': row[1],
                'competitor_websites': json.loads(row[2]),
                'created_at': row[3],
                'analysis_type': row[4]
            })
        
        return results


class NLPReportGenerator:
    """Generate NLP reports from website content"""
    
    def __init__(self, user_id: str = "system"):
        self.user_id = user_id
        self.ollama = OllamaProjectExecutor(model="phi:latest")
    
    def extract_keywords(self, text: str, top_n: int = 10) -> List[str]:
        """Extract top keywords from text"""
        # Simple keyword extraction: split by spaces, remove common words
        stop_words = {
            'the', 'a', 'an', 'and', 'or', 'but', 'in', 'on', 'at', 'to', 'for',
            'of', 'is', 'are', 'was', 'were', 'be', 'been', 'being', 'have', 'has',
            'do', 'does', 'did', 'will', 'would', 'should', 'could', 'may', 'might',
            'must', 'can', 'you', 'i', 'me', 'he', 'she', 'it', 'we', 'they'
        }
        
        words = re.findall(r'\b\w+\b', text.lower())
        keywords = [w for w in words if w not in stop_words and len(w) > 3]
        
        # Count occurrences
        keyword_counts = {}
        for kw in keywords:
            keyword_counts[kw] = keyword_counts.get(kw, 0) + 1
        
        # Get top keywords
        sorted_kw = sorted(keyword_counts.items(), key=lambda x: x[1], reverse=True)
        return [kw[0] for kw in sorted_kw[:top_n]]
    
    def extract_entities(self, text: str) -> Dict[str, List[str]]:
        """Extract entities: companies, features, actions"""
        entities = {
            'features': [],
            'benefits': [],
            'actions': []
        }
        
        # Look for feature patterns
        feature_patterns = [
            r'feature[s]?:?\s*([^.!?]+)',
            r'offer[s]?:?\s*([^.!?]+)',
            r'provide[s]?:?\s*([^.!?]+)',
            r'include[s]?:?\s*([^.!?]+)',
        ]
        
        for pattern in feature_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            entities['features'].extend([m.strip()[:50] for m in matches])
        
        # Look for benefit patterns
        benefit_patterns = [
            r'benefit[s]?:?\s*([^.!?]+)',
            r'advantage[s]?:?\s*([^.!?]+)',
            r'improve[s]?:?\s*([^.!?]+)',
            r'help[s]?:?\s*([^.!?]+)',
        ]
        
        for pattern in benefit_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            entities['benefits'].extend([m.strip()[:50] for m in matches])
        
        # Look for action/CTA patterns
        action_patterns = [
            r'(get started|sign up|download|try|register|buy|subscribe|contact|learn more)',
        ]
        
        for pattern in action_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            entities['actions'].extend(matches)
        
        return entities
    
    def calculate_sentiment(self, text: str) -> str:
        """Simple sentiment analysis (positive/neutral/negative)"""
        positive_words = ['great', 'excellent', 'amazing', 'best', 'awesome', 'perfect',
                         'love', 'good', 'better', 'top', 'leading', 'innovative']
        negative_words = ['bad', 'worst', 'terrible', 'poor', 'weak', 'slow',
                         'outdated', 'broken', 'issue', 'problem', 'fail', 'limited']
        
        text_lower = text.lower()
        pos_count = sum(1 for word in positive_words if word in text_lower)
        neg_count = sum(1 for word in negative_words if word in text_lower)
        
        if pos_count > neg_count:
            return 'positive'
        elif neg_count > pos_count:
            return 'negative'
        else:
            return 'neutral'
    
    def generate_nlp_report(self, website_url: str, website_content: str, 
                          title: str = "", description: str = "") -> Dict[str, Any]:
        """Generate complete NLP report for a website"""
        logger.info(f"[{self.user_id}] Generating NLP report for {website_url}")
        
        # Extract information
        keywords = self.extract_keywords(website_content)
        entities = self.extract_entities(website_content)
        sentiment = self.calculate_sentiment(website_content)
        
        # Count metrics
        word_count = len(website_content.split())
        sentence_count = len(re.split(r'[.!?]+', website_content))
        
        nlp_report = {
            'website_url': website_url,
            'generated_at': datetime.now().isoformat(),
            'metrics': {
                'word_count': word_count,
                'sentence_count': sentence_count,
                'keyword_count': len(keywords)
            },
            'keywords': keywords,
            'entities': entities,
            'sentiment': sentiment,
            'title': title,
            'description': description,
            'content_summary': website_content[:500] if len(website_content) > 500 else website_content
        }
        
        logger.info(f"[{self.user_id}] NLP report generated: {len(keywords)} keywords, sentiment={sentiment}")
        return nlp_report


class ImportCardGenerator:
    """Generate import cards from NLP reports"""
    
    def __init__(self, user_id: str = "system"):
        self.user_id = user_id
    
    def create_strength_card(self, competitor_name: str, strength: str, evidence: str) -> Dict[str, Any]:
        """Create a strength card"""
        return {
            'type': 'strength',
            'competitor': competitor_name,
            'title': f"Competitor Strength: {strength[:40]}",
            'description': strength,
            'evidence': evidence[:100],
            'icon': '⭐',
            'color': 'green',
            'priority': 'high'
        }
    
    def create_threat_card(self, competitor_name: str, threat: str, impact: str) -> Dict[str, Any]:
        """Create a threat card"""
        return {
            'type': 'threat',
            'competitor': competitor_name,
            'title': f"Threat from {competitor_name}: {threat[:30]}",
            'description': threat,
            'impact': impact,
            'icon': '⚠️',
            'color': 'red',
            'priority': 'critical'
        }
    
    def create_opportunity_card(self, opportunity: str, action: str, benefit: str) -> Dict[str, Any]:
        """Create an opportunity card"""
        return {
            'type': 'opportunity',
            'title': f"Opportunity: {opportunity[:40]}",
            'description': opportunity,
            'action': action,
            'potential_benefit': benefit,
            'icon': '💡',
            'color': 'blue',
            'priority': 'medium'
        }
    
    def create_feature_gap_card(self, feature: str, competitor: str, your_status: str) -> Dict[str, Any]:
        """Create a feature gap card"""
        return {
            'type': 'feature_gap',
            'title': f"Missing Feature: {feature[:40]}",
            'feature': feature,
            'competitor_has': competitor,
            'your_status': your_status,
            'icon': '🔧',
            'color': 'orange',
            'priority': 'medium'
        }
    
    def generate_cards_from_analysis(self, analysis: Dict[str, Any], nlp_reports: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate import cards from competitive analysis and NLP reports"""
        logger.info(f"[{self.user_id}] Generating import cards")
        
        cards = []
        
        # Create threat cards from competitor weaknesses
        if 'critical_weaknesses' in analysis:
            for weakness in analysis.get('critical_weaknesses', [])[:5]:
                card = self.create_threat_card(
                    competitor_name=analysis.get('your_website', 'Competitor'),
                    threat=weakness.get('dimension', 'Unknown'),
                    impact=f"Gap of {weakness.get('gap', 0)} points"
                )
                cards.append(card)
        
        # Create strength cards from strengths
        if 'strengths_you_have' in analysis:
            for strength in analysis.get('strengths_you_have', [])[:5]:
                card = self.create_strength_card(
                    competitor_name=analysis.get('your_website', 'Your Site'),
                    strength=strength.get('dimension', 'Feature'),
                    evidence=strength.get('action', '')
                )
                cards.append(card)
        
        # Create opportunity cards from recommendations
        if 'strategic_recommendations' in analysis:
            for rec in analysis.get('strategic_recommendations', [])[:5]:
                if rec.get('priority') == 'P1':
                    card = self.create_opportunity_card(
                        opportunity=rec.get('action', 'Improvement')[:50],
                        action=rec.get('action', ''),
                        benefit=rec.get('expected_impact', '')
                    )
                    cards.append(card)
        
        # Create feature gap cards from NLP keywords
        for website_url, nlp_data in nlp_reports.items():
            keywords = nlp_data.get('keywords', [])
            for keyword in keywords[:3]:
                card = self.create_feature_gap_card(
                    feature=keyword,
                    competitor=website_url,
                    your_status='Check if we have'
                )
                cards.append(card)
        
        logger.info(f"[{self.user_id}] Generated {len(cards)} import cards")
        return cards


class OllamaInsightGenerator:
    """Feed NLP reports and cards to Ollama for final insights"""
    
    def __init__(self, user_id: str = "system"):
        self.user_id = user_id
        self.ollama = OllamaProjectExecutor(model="phi:latest")
    
    def generate_insights_from_nlp(self, nlp_reports: Dict[str, Any], 
                                   import_cards: List[Dict[str, Any]]) -> str:
        """Generate strategic insights by feeding NLP + cards to Ollama"""
        logger.info(f"[{self.user_id}] Generating Ollama insights from NLP reports")
        
        # Prepare data for Ollama
        nlp_summary = json.dumps(nlp_reports, indent=2)[:3000]  # Limit size
        cards_summary = json.dumps(import_cards, indent=2)[:2000]
        
        prompt = f"""
Based on these NLP analysis reports and competitive intelligence cards, 
generate actionable strategic insights for the CEO.

NLP REPORTS:
{nlp_summary}

INTELLIGENCE CARDS:
{cards_summary}

Provide insights in this format:
1. KEY FINDINGS (what stands out)
2. COMPETITIVE GAPS (where we're weak)
3. MARKET OPPORTUNITIES (what we can do)
4. IMMEDIATE ACTIONS (next 30 days)
5. STRATEGIC PRIORITIES (next 90 days)

Be concise and specific.
"""
        
        result = self.ollama._safe_chat(
            system_prompt="You are a competitive intelligence analyst. Generate strategic insights.",
            user_content=prompt,
            operation_name="insight_generation"
        )
        
        response_text = result.get('content', result) if isinstance(result, dict) else result
        logger.info(f"[{self.user_id}] Ollama insights generated")
        
        return response_text


class CompetitiveIntelligencePipeline:
    """Complete pipeline: Analysis -> History -> NLP -> Cards -> Ollama Insights"""
    
    def __init__(self, user_id: str = "system"):
        self.user_id = user_id
        self.history = HistoryManager()
        self.nlp_gen = NLPReportGenerator(user_id=user_id)
        self.card_gen = ImportCardGenerator(user_id=user_id)
        self.insight_gen = OllamaInsightGenerator(user_id=user_id)
    
    def process_analysis(self, your_website: str, competitor_websites: List[str],
                        analysis_results: Dict[str, Any], 
                        website_contents: Dict[str, str]) -> Dict[str, Any]:
        """
        Complete pipeline: save analysis, generate NLP, create cards, get Ollama insights
        """
        logger.info(f"[{self.user_id}] Starting complete competitive intelligence pipeline")
        
        # Step 1: Save analysis to history
        analysis_id = self.history.save_analysis(
            self.user_id, your_website, competitor_websites, analysis_results
        )
        
        # Step 2: Generate NLP reports for each website
        nlp_reports = {}
        for website_url, content in website_contents.items():
            nlp_report = self.nlp_gen.generate_nlp_report(
                website_url=website_url,
                website_content=content,
                title=analysis_results.get('title', ''),
                description=analysis_results.get('description', '')
            )
            nlp_reports[website_url] = nlp_report
        
        # Step 3: Generate import cards from analysis and NLP
        import_cards = self.card_gen.generate_cards_from_analysis(
            analysis_results, nlp_reports
        )
        
        # Step 4: Generate Ollama insights
        ollama_insights = self.insight_gen.generate_insights_from_nlp(
            nlp_reports, import_cards
        )
        
        # Step 5: Compile complete result
        result = {
            'analysis_id': analysis_id,
            'user_id': self.user_id,
            'your_website': your_website,
            'competitor_websites': competitor_websites,
            'timestamp': datetime.now().isoformat(),
            'analysis_results': analysis_results,
            'nlp_reports': nlp_reports,
            'import_cards': import_cards,
            'ollama_insights': ollama_insights,
            'summary': {
                'nlp_keywords_found': sum(len(r.get('keywords', [])) for r in nlp_reports.values()),
                'import_cards_generated': len(import_cards),
                'insights_status': 'generated' if ollama_insights else 'failed'
            }
        }
        
        logger.info(f"[{self.user_id}] Pipeline complete: ID={analysis_id}")
        return result


if __name__ == "__main__":
    # Example usage
    pipeline = CompetitiveIntelligencePipeline(user_id="ceo_analysis_2026")
    
    # Sample data
    sample_analysis = {
        'overall_competitive_position': '2nd place',
        'critical_weaknesses': [
            {'dimension': 'UX Design', 'gap': 4, 'why_losing': 'Poor navigation'},
            {'dimension': 'SEO Strategy', 'gap': 3, 'why_losing': 'Low keyword coverage'}
        ],
        'strengths_you_have': [
            {'dimension': 'Features', 'action': 'Market heavily'},
            {'dimension': 'Content Quality', 'action': 'Leverage this'}
        ],
        'strategic_recommendations': [
            {'priority': 'P1', 'action': 'Improve UX design', 'expected_impact': 'Match competitors'}
        ]
    }
    
    sample_contents = {
        'daraz.pk': 'Daraz is a leading e-commerce platform offering great features...',
        'amazon.com': 'Amazon provides excellent shopping experience with best features...'
    }
    
    result = pipeline.process_analysis(
        your_website='daraz.pk',
        competitor_websites=['amazon.com', 'shopee.com'],
        analysis_results=sample_analysis,
        website_contents=sample_contents
    )
    
    print(json.dumps(result, indent=2, default=str))
