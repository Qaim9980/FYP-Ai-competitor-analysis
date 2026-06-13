"""
Chat and Strategy Decision Module
Allows users to interactively chat about competitive analysis reports and devise strategies
Saves strategies to persistent storage for future reference

Features:
✅ Load and review competitive analysis reports
✅ Interactive chat about report findings
✅ Strategy creation and refinement
✅ Strategy saving and retrieval from database
✅ Multi-turn conversation context management
"""

import json
import sqlite3
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional
import os
import importlib.util
from pathlib import Path

# Configure logging FIRST
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load Ollama executor for LLM-powered chat (optional)
OllamaProjectExecutor = None
try:
    spec = importlib.util.spec_from_file_location(
        "ollama_chat_model",
        "D:\\FYP\\fyp v3 by hand\\ollama chat model.py"
    )
    if spec and spec.loader:
        ollama_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ollama_module)
        OllamaProjectExecutor = ollama_module.OllamaProjectExecutor
        logger.info("Ollama executor loaded successfully")
except Exception as e:
    logger.warning(f"Could not load Ollama executor: {e}. Chat functionality will use fallback responses.")


class StrategyDatabase:
    """Manages strategy storage and retrieval in SQLite database"""
    
    def __init__(self, db_path: str = "strategy_history.db"):
        self.db_path = db_path
        self._initialize_database()
    
    def _initialize_database(self):
        """Create strategy tables if they don't exist"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Strategies table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS strategies (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    analysis_id TEXT,
                    strategy_name TEXT NOT NULL,
                    strategy_content TEXT NOT NULL,
                    priority TEXT DEFAULT 'medium',
                    status TEXT DEFAULT 'draft',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Chat history table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS chat_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    strategy_id INTEGER,
                    message_type TEXT,
                    content TEXT NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Strategy actions table
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS strategy_actions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    strategy_id INTEGER NOT NULL,
                    action_item TEXT NOT NULL,
                    timeline TEXT,
                    owner TEXT,
                    status TEXT DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (strategy_id) REFERENCES strategies (id)
                )
            ''')
            
            conn.commit()
            conn.close()
            logger.info(f"Database initialized: {self.db_path}")
        except Exception as e:
            logger.error(f"Database initialization error: {e}")
            raise
    
    def save_strategy(self, user_id: str, strategy_name: str, strategy_content: Dict[str, Any], 
                     analysis_id: Optional[str] = None, priority: str = "medium") -> int:
        """Save strategy to database"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO strategies (user_id, analysis_id, strategy_name, strategy_content, priority, status)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (user_id, analysis_id, strategy_name, json.dumps(strategy_content), priority, 'draft'))
            
            strategy_id = cursor.lastrowid
            conn.commit()
            conn.close()
            
            logger.info(f"Strategy saved: ID={strategy_id}, User={user_id}")
            return strategy_id
        except Exception as e:
            logger.error(f"Error saving strategy: {e}")
            raise
    
    def get_strategy(self, strategy_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve a specific strategy"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute('SELECT * FROM strategies WHERE id = ?', (strategy_id,))
            row = cursor.fetchone()
            conn.close()
            
            if row:
                return {
                    'id': row['id'],
                    'user_id': row['user_id'],
                    'strategy_name': row['strategy_name'],
                    'strategy_content': json.loads(row['strategy_content']),
                    'priority': row['priority'],
                    'status': row['status'],
                    'created_at': row['created_at'],
                    'updated_at': row['updated_at']
                }
            return None
        except Exception as e:
            logger.error(f"Error retrieving strategy: {e}")
            return None
    
    def get_user_strategies(self, user_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Get all strategies for a user"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            cursor.execute(
                'SELECT * FROM strategies WHERE user_id = ? ORDER BY created_at DESC LIMIT ?',
                (user_id, limit)
            )
            rows = cursor.fetchall()
            conn.close()
            
            strategies = []
            for row in rows:
                strategies.append({
                    'id': row['id'],
                    'user_id': row['user_id'],
                    'strategy_name': row['strategy_name'],
                    'strategy_content': json.loads(row['strategy_content']),
                    'priority': row['priority'],
                    'status': row['status'],
                    'created_at': row['created_at']
                })
            
            return strategies
        except Exception as e:
            logger.error(f"Error retrieving user strategies: {e}")
            return []
    
    def update_strategy(self, strategy_id: int, updates: Dict[str, Any]) -> bool:
        """Update an existing strategy"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            set_clause = []
            values = []
            
            if 'strategy_content' in updates:
                set_clause.append('strategy_content = ?')
                values.append(json.dumps(updates['strategy_content']))
            
            if 'status' in updates:
                set_clause.append('status = ?')
                values.append(updates['status'])
            
            if 'priority' in updates:
                set_clause.append('priority = ?')
                values.append(updates['priority'])
            
            if 'strategy_name' in updates:
                set_clause.append('strategy_name = ?')
                values.append(updates['strategy_name'])
            
            set_clause.append('updated_at = ?')
            values.append(datetime.now().isoformat())
            
            values.append(strategy_id)
            
            query = f"UPDATE strategies SET {', '.join(set_clause)} WHERE id = ?"
            cursor.execute(query, values)
            conn.commit()
            conn.close()
            
            logger.info(f"Strategy updated: ID={strategy_id}")
            return True
        except Exception as e:
            logger.error(f"Error updating strategy: {e}")
            return False
    
    def save_chat_message(self, user_id: str, message_type: str, content: str, 
                         strategy_id: Optional[int] = None) -> bool:
        """Save chat message to history"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO chat_history (user_id, strategy_id, message_type, content)
                VALUES (?, ?, ?, ?)
            ''', (user_id, strategy_id, message_type, content))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            logger.error(f"Error saving chat message: {e}")
            return False

    def get_chat_history(self, user_id: str, strategy_id: int, limit: int = 200) -> List[Dict[str, Any]]:
        """Get chat history for a strategy and user"""
        try:
            conn = sqlite3.connect(self.db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()

            cursor.execute(
                '''
                SELECT id, message_type, content, timestamp
                FROM chat_history
                WHERE user_id = ? AND strategy_id = ?
                ORDER BY id ASC
                LIMIT ?
                ''',
                (user_id, strategy_id, limit)
            )
            rows = cursor.fetchall()
            conn.close()

            history: List[Dict[str, Any]] = []
            for row in rows:
                history.append(
                    {
                        "id": str(row["id"]),
                        "type": row["message_type"] or "assistant",
                        "content": row["content"] or "",
                        "timestamp": row["timestamp"] or datetime.now().isoformat(),
                    }
                )
            return history
        except Exception as e:
            logger.error(f"Error retrieving chat history: {e}")
            return []
    
    def add_strategy_action(self, strategy_id: int, action_item: str, 
                           timeline: Optional[str] = None, owner: Optional[str] = None) -> bool:
        """Add action item to strategy"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO strategy_actions (strategy_id, action_item, timeline, owner)
                VALUES (?, ?, ?, ?)
            ''', (strategy_id, action_item, timeline, owner))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            logger.error(f"Error adding strategy action: {e}")
            return False


class ReportLoader:
    """Load and parse competitive analysis reports"""
    
    def __init__(self, report_dir: str = "result"):
        self.report_dir = report_dir
    
    def load_report(self) -> Optional[Dict[str, Any]]:
        """Load the latest competitive analysis report"""
        try:
            report_data = {}
            
            # Load analysis
            analysis_path = os.path.join(self.report_dir, "competitive_analysis.json")
            if os.path.exists(analysis_path):
                with open(analysis_path, 'r') as f:
                    report_data['competitive_analysis'] = json.load(f)
            
            # Load NLP reports
            nlp_path = os.path.join(self.report_dir, "nlp_reports.json")
            if os.path.exists(nlp_path):
                with open(nlp_path, 'r') as f:
                    report_data['nlp_reports'] = json.load(f)
            
            # Load import cards
            cards_path = os.path.join(self.report_dir, "import_cards.json")
            if os.path.exists(cards_path):
                with open(cards_path, 'r') as f:
                    report_data['import_cards'] = json.load(f)
            
            # Load full analysis
            full_path = os.path.join(self.report_dir, "full_analysis.json")
            if os.path.exists(full_path):
                with open(full_path, 'r') as f:
                    report_data['full_analysis'] = json.load(f)
            
            if report_data:
                logger.info("Report loaded successfully")
                return report_data
            else:
                logger.warning("No report files found")
                return None
        except Exception as e:
            logger.error(f"Error loading report: {e}")
            return None
    
    def get_report_summary(self, report: Dict[str, Any]) -> str:
        """Generate a summary of the report for chat context"""
        summary = "## Competitive Analysis Report Summary\n\n"
        
        if 'competitive_analysis' in report:
            analysis = report['competitive_analysis']
            summary += "### Competitive Comparison:\n"
            if isinstance(analysis, dict):
                for key, value in analysis.items():
                    if isinstance(value, dict) and 'score' in value:
                        summary += f"- {key}: Score {value.get('score', 'N/A')}\n"
        
        if 'import_cards' in report:
            cards = report['import_cards']
            summary += "\n### Key Insights:\n"
            if isinstance(cards, list):
                for card in cards[:5]:
                    if isinstance(card, dict):
                        summary += f"- [{card.get('type', 'insight')}] {card.get('title', 'No title')}\n"
        
        if 'nlp_reports' in report:
            nlp = report['nlp_reports']
            summary += "\n### NLP Analysis:\n"
            if isinstance(nlp, dict):
                for website, data in nlp.items():
                    if isinstance(data, dict):
                        summary += f"- {website}: {data.get('sentiment', 'neutral')} sentiment\n"
        
        return summary


class StrategyChat:
    """Interactive chat interface for discussing reports and creating strategies"""
    
    def __init__(self, user_id: str = "user_001", model: str = "qwen2.5-coder:1.5b"):
        self.user_id = user_id
        self.ollama = OllamaProjectExecutor(model=model, max_input_size=12000)
        self.db = StrategyDatabase()
        self.report_loader = ReportLoader()
        self.conversation_history = []
        self.current_report = None
        self.current_strategy = None
    
    def load_report_context(self) -> bool:
        """Load the competitive analysis report"""
        self.current_report = self.report_loader.load_report()
        if self.current_report:
            logger.info("Report context loaded for chat")
            return True
        else:
            logger.warning("No report found")
            return False
    
    def chat_about_report(self, user_message: str) -> str:
        """Chat about the report using LLM"""
        try:
            # Build context from report
            report_summary = ""
            if self.current_report:
                report_summary = self.report_loader.get_report_summary(self.current_report)
            
            # Build conversation history context
            history_context = ""
            if self.conversation_history:
                history_context = "\n### Recent Conversation:\n"
                for msg in self.conversation_history[-5:]:  # Last 5 messages
                    history_context += f"- {msg['type']}: {msg['content'][:200]}...\n"
            
            # Create prompt
            prompt = f"""You are a strategic business advisor analyzing a competitive analysis report.

{report_summary}

{history_context}

User Question: {user_message}

Provide a concise, actionable response based on the competitive analysis data. If discussing strategies, suggest specific improvements."""
            
            # Get response from Ollama
            response = self.ollama.chat(prompt)
            
            # Store in history
            self.conversation_history.append({
                'type': 'user',
                'content': user_message,
                'timestamp': datetime.now().isoformat()
            })
            self.conversation_history.append({
                'type': 'assistant',
                'content': response,
                'timestamp': datetime.now().isoformat()
            })
            
            # Save to database
            self.db.save_chat_message(self.user_id, 'user', user_message, 
                                     self.current_strategy.get('id') if self.current_strategy else None)
            self.db.save_chat_message(self.user_id, 'assistant', response,
                                     self.current_strategy.get('id') if self.current_strategy else None)
            
            return response
        except Exception as e:
            logger.error(f"Error in chat: {e}")
            return f"Error processing request: {str(e)}"
    
    def create_strategy(self, strategy_name: str, initial_description: str = "") -> Optional[Dict[str, Any]]:
        """Create a new strategy"""
        try:
            strategy_content = {
                'name': strategy_name,
                'description': initial_description,
                'objectives': [],
                'action_items': [],
                'timeline': [],
                'kpis': [],
                'risks': [],
                'created_from_report': self.current_report is not None
            }
            
            strategy_id = self.db.save_strategy(
                user_id=self.user_id,
                strategy_name=strategy_name,
                strategy_content=strategy_content
            )
            
            self.current_strategy = {
                'id': strategy_id,
                'name': strategy_name,
                'content': strategy_content
            }
            
            logger.info(f"Strategy created: {strategy_name} (ID: {strategy_id})")
            return self.current_strategy
        except Exception as e:
            logger.error(f"Error creating strategy: {e}")
            return None
    
    def refine_strategy(self, refinement_request: str) -> str:
        """Use LLM to refine the current strategy"""
        if not self.current_strategy:
            return "No strategy selected. Please create or select a strategy first."
        
        try:
            prompt = f"""You are a strategic business advisor refining a competitive strategy.

Current Strategy: {self.current_strategy['name']}
Description: {self.current_strategy['content'].get('description', '')}
Objectives: {', '.join(self.current_strategy['content'].get('objectives', []))}
Action Items: {', '.join(self.current_strategy['content'].get('action_items', []))}

User Request: {refinement_request}

Provide specific recommendations to improve this strategy. Be concrete and actionable."""
            
            response = self.ollama.chat(prompt)
            
            # Store in history
            self.conversation_history.append({
                'type': 'refinement',
                'content': f"Request: {refinement_request}\nResponse: {response}",
                'timestamp': datetime.now().isoformat()
            })
            
            return response
        except Exception as e:
            logger.error(f"Error refining strategy: {e}")
            return f"Error processing request: {str(e)}"
    
    def add_objective(self, objective: str) -> bool:
        """Add objective to current strategy"""
        if not self.current_strategy:
            return False
        
        self.current_strategy['content']['objectives'].append(objective)
        return self.db.update_strategy(
            self.current_strategy['id'],
            {'strategy_content': self.current_strategy['content']}
        )
    
    def add_action_item(self, action: str, timeline: Optional[str] = None, owner: Optional[str] = None) -> bool:
        """Add action item to current strategy"""
        if not self.current_strategy:
            return False
        
        self.current_strategy['content']['action_items'].append(action)
        success = self.db.update_strategy(
            self.current_strategy['id'],
            {'strategy_content': self.current_strategy['content']}
        )
        
        if success:
            self.db.add_strategy_action(self.current_strategy['id'], action, timeline, owner)
        
        return success
    
    def save_strategy(self, status: str = 'draft') -> bool:
        """Save/finalize the current strategy"""
        if not self.current_strategy:
            return False
        
        return self.db.update_strategy(
            self.current_strategy['id'],
            {'status': status}
        )
    
    def get_strategy_summary(self) -> str:
        """Get a formatted summary of the current strategy"""
        if not self.current_strategy:
            return "No strategy loaded"
        
        content = self.current_strategy['content']
        summary = f"## Strategy: {self.current_strategy['name']}\n\n"
        summary += f"**Description:** {content.get('description', 'N/A')}\n\n"
        
        if content.get('objectives'):
            summary += "**Objectives:**\n"
            for obj in content['objectives']:
                summary += f"- {obj}\n"
            summary += "\n"
        
        if content.get('action_items'):
            summary += "**Action Items:**\n"
            for action in content['action_items']:
                summary += f"- {action}\n"
            summary += "\n"
        
        return summary


class InteractiveSession:
    """Main interactive session handler"""
    
    def __init__(self, user_id: str = "user_001"):
        self.user_id = user_id
        self.chat = StrategyChat(user_id=user_id)
        self.running = True
    
    def print_menu(self):
        """Display main menu"""
        print("\n" + "="*60)
        print("COMPETITIVE ANALYSIS - CHAT & STRATEGY BUILDER")
        print("="*60)
        print("\n[1] Load Report")
        print("[2] Chat About Report")
        print("[3] Create New Strategy")
        print("[4] Refine Current Strategy")
        print("[5] Add Objective to Strategy")
        print("[6] Add Action Item to Strategy")
        print("[7] View Strategy Summary")
        print("[8] Save Strategy")
        print("[9] View My Strategies")
        print("[0] Exit")
        print("\n" + "-"*60)
    
    def run(self):
        """Run the interactive session"""
        print("\n🚀 Starting Chat & Strategy Session...\n")
        
        while self.running:
            self.print_menu()
            choice = input("Enter your choice: ").strip()
            
            if choice == "1":
                self._load_report()
            elif choice == "2":
                self._chat_about_report()
            elif choice == "3":
                self._create_strategy()
            elif choice == "4":
                self._refine_strategy()
            elif choice == "5":
                self._add_objective()
            elif choice == "6":
                self._add_action_item()
            elif choice == "7":
                self._view_strategy_summary()
            elif choice == "8":
                self._save_strategy()
            elif choice == "9":
                self._view_strategies()
            elif choice == "0":
                self.running = False
                print("\n✅ Session ended. Strategies saved to database.")
            else:
                print("❌ Invalid choice. Please try again.")
    
    def _load_report(self):
        """Load competitive analysis report"""
        print("\n📊 Loading report...")
        if self.chat.load_report_context():
            summary = self.chat.report_loader.get_report_summary(self.chat.current_report)
            print("\n" + summary)
            print("\n✅ Report loaded. You can now chat about it or create strategies.")
        else:
            print("❌ Failed to load report. Make sure report files exist in 'result' directory.")
    
    def _chat_about_report(self):
        """Chat about the report"""
        if not self.chat.current_report:
            print("❌ Please load a report first using option [1]")
            return
        
        print("\n💬 Chat Mode (type 'exit' to return to menu)")
        print("-"*60)
        
        while True:
            question = input("\nYour question: ").strip()
            if question.lower() == 'exit':
                break
            if question:
                print("\n🤔 Analyzing...")
                response = self.chat.chat_about_report(question)
                print(f"\n🤖 Assistant: {response}")
    
    def _create_strategy(self):
        """Create a new strategy"""
        print("\n✨ Create New Strategy")
        print("-"*60)
        
        name = input("Strategy name: ").strip()
        description = input("Brief description: ").strip()
        
        if name:
            strategy = self.chat.create_strategy(name, description)
            if strategy:
                print(f"\n✅ Strategy created: {strategy['name']}")
                print(f"Strategy ID: {strategy['id']}")
            else:
                print("❌ Failed to create strategy")
        else:
            print("❌ Strategy name is required")
    
    def _refine_strategy(self):
        """Refine current strategy using LLM"""
        if not self.chat.current_strategy:
            print("❌ Please create a strategy first")
            return
        
        print(f"\n🔧 Refining Strategy: {self.chat.current_strategy['name']}")
        print("-"*60)
        
        request = input("What refinement do you need? ").strip()
        if request:
            print("\n💭 Processing...")
            response = self.chat.refine_strategy(request)
            print(f"\n🤖 Refinement Suggestion:\n{response}")
    
    def _add_objective(self):
        """Add objective to strategy"""
        if not self.chat.current_strategy:
            print("❌ Please create a strategy first")
            return
        
        objective = input("Enter objective: ").strip()
        if objective:
            if self.chat.add_objective(objective):
                print(f"✅ Objective added")
            else:
                print("❌ Failed to add objective")
        else:
            print("❌ Objective cannot be empty")
    
    def _add_action_item(self):
        """Add action item to strategy"""
        if not self.chat.current_strategy:
            print("❌ Please create a strategy first")
            return
        
        action = input("Action item: ").strip()
        timeline = input("Timeline (optional): ").strip() or None
        owner = input("Owner (optional): ").strip() or None
        
        if action:
            if self.chat.add_action_item(action, timeline, owner):
                print("✅ Action item added")
            else:
                print("❌ Failed to add action item")
        else:
            print("❌ Action item cannot be empty")
    
    def _view_strategy_summary(self):
        """View current strategy summary"""
        summary = self.chat.get_strategy_summary()
        print("\n" + summary)
    
    def _save_strategy(self):
        """Save/finalize strategy"""
        if not self.chat.current_strategy:
            print("❌ No strategy to save")
            return
        
        print("\nStrategy Status Options:")
        print("[1] Draft")
        print("[2] Active")
        print("[3] Completed")
        
        status_choice = input("Select status: ").strip()
        status_map = {"1": "draft", "2": "active", "3": "completed"}
        status = status_map.get(status_choice, "draft")
        
        if self.chat.save_strategy(status):
            print(f"✅ Strategy saved with status: {status}")
        else:
            print("❌ Failed to save strategy")
    
    def _view_strategies(self):
        """View all user strategies"""
        strategies = self.chat.db.get_user_strategies(self.user_id)
        
        if not strategies:
            print("\n📋 No strategies found")
            return
        
        print("\n📋 Your Strategies:")
        print("-"*60)
        
        for i, strategy in enumerate(strategies, 1):
            print(f"\n{i}. {strategy['strategy_name']}")
            print(f"   Status: {strategy['status']}")
            print(f"   Priority: {strategy['priority']}")
            print(f"   Created: {strategy['created_at']}")
        
        # Option to load a strategy
        choice = input("\nLoad a strategy? (Enter number or 'n'): ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(strategies):
            selected = strategies[int(choice) - 1]
            self.chat.current_strategy = {
                'id': selected['id'],
                'name': selected['strategy_name'],
                'content': selected['strategy_content']
            }
            print(f"✅ Loaded: {selected['strategy_name']}")


def main():
    """Main entry point"""
    print("\n" + "="*60)
    print("COMPETITIVE ANALYSIS - CHAT & STRATEGY SYSTEM")
    print("="*60)
    
    user_id = input("\nEnter your user ID (default: user_001): ").strip() or "user_001"
    
    session = InteractiveSession(user_id=user_id)
    session.run()


if __name__ == "__main__":
    main()
