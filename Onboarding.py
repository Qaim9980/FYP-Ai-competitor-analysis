"""
AI-Powered User Onboarding System
Converses with user to build a comprehensive profile for competitive intelligence
Generates JSON profile used by Chat_and_Decision.py and other modules

Features:
✅ Natural conversational onboarding with LLM
✅ Comprehensive profile data collection
✅ JSON profile generation
✅ Profile persistence and retrieval
✅ Adaptive follow-up questions based on responses
✅ Profile validation and enhancement
"""

import json
import logging
import os
from datetime import datetime
from typing import Dict, List, Any, Optional
import importlib.util
from utils.ollama_json_parser import parse_ollama_json

# Configure logging FIRST
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Load Ollama executor for conversational AI (optional)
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
    logger.warning(f"Could not load Ollama executor: {e}. Onboarding will use fallback responses.")


class ProfileManager:
    """Manages user profile storage and retrieval"""
    
    def __init__(self, profiles_dir: str = "user_profiles"):
        self.profiles_dir = profiles_dir
        self._ensure_directory()
    
    def _ensure_directory(self):
        """Create profiles directory if it doesn't exist"""
        if not os.path.exists(self.profiles_dir):
            os.makedirs(self.profiles_dir)
            logger.info(f"Created profiles directory: {self.profiles_dir}")
    
    def save_profile(self, user_id: str, profile: Dict[str, Any]) -> bool:
        """Save user profile to JSON file"""
        try:
            profile['last_updated'] = datetime.now().isoformat()
            
            file_path = os.path.join(self.profiles_dir, f"{user_id}_profile.json")
            with open(file_path, 'w') as f:
                json.dump(profile, f, indent=2)
            
            logger.info(f"Profile saved: {user_id}")
            return True
        except Exception as e:
            logger.error(f"Error saving profile: {e}")
            return False
    
    def load_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Load user profile from JSON file"""
        try:
            file_path = os.path.join(self.profiles_dir, f"{user_id}_profile.json")
            
            if os.path.exists(file_path):
                with open(file_path, 'r') as f:
                    profile = json.load(f)
                logger.info(f"Profile loaded: {user_id}")
                return profile
            else:
                logger.warning(f"Profile not found: {user_id}")
                return None
        except Exception as e:
            logger.error(f"Error loading profile: {e}")
            return None
    
    def list_profiles(self) -> List[str]:
        """List all available user profiles"""
        try:
            profiles = []
            if os.path.exists(self.profiles_dir):
                for file in os.listdir(self.profiles_dir):
                    if file.endswith("_profile.json"):
                        user_id = file.replace("_profile.json", "")
                        profiles.append(user_id)
            return profiles
        except Exception as e:
            logger.error(f"Error listing profiles: {e}")
            return []
    
    def delete_profile(self, user_id: str) -> bool:
        """Delete a user profile"""
        try:
            file_path = os.path.join(self.profiles_dir, f"{user_id}_profile.json")
            if os.path.exists(file_path):
                os.remove(file_path)
                logger.info(f"Profile deleted: {user_id}")
                return True
            return False
        except Exception as e:
            logger.error(f"Error deleting profile: {e}")
            return False


class OnboardingConversation:
    """Manages conversational onboarding with AI"""
    
    def __init__(self, user_id: str, model: str = "qwen2.5-coder:1.5b"):
        self.user_id = user_id
        self.ollama = OllamaProjectExecutor(model=model, max_input_size=12000)
        self.profile = self._initialize_profile()
        self.conversation_history = []
        self.current_section = 0
        self.sections = [
            "personal_info",
            "business_info",
            "company_details",
            "market_position",
            "goals_objectives",
            "challenges",
            "resources",
            "preferences"
        ]
    
    def _initialize_profile(self) -> Dict[str, Any]:
        """Initialize empty profile structure"""
        return {
            'user_id': self.user_id,
            'created_at': datetime.now().isoformat(),
            'onboarding_status': 'in_progress',
            'personal_info': {},
            'business_info': {},
            'company_details': {},
            'market_position': {},
            'goals_objectives': {},
            'challenges': {},
            'resources': {},
            'preferences': {}
        }
    
    def _get_section_prompt(self, section: str, answers: Dict[str, Any]) -> str:
        """Generate conversational prompt for a section"""
        prompts = {
            'personal_info': f"""You're an AI advisor helping {self.user_id} set up their competitive intelligence profile. 

Start warm and friendly. Ask about their name and role in the company:
1. What's your name?
2. What's your job title/role?
3. How long have you been in this role?

Keep it conversational, not like a form. Ask one question at a time and build on their responses.""",

            'business_info': f"""Great! Now let's understand their business better.
Current answers: {json.dumps(answers.get('personal_info', {}), indent=2)}

Ask about:
1. What industry/sector are they in?
2. What products/services do they offer?
3. What's their business model? (B2B, B2C, marketplace, etc.)

Make it conversational and engaging. Show you're interested in their business.""",

            'company_details': f"""Now dive into company specifics.
Current answers: {json.dumps(answers.get('business_info', {}), indent=2)}

Ask about:
1. How many employees?
2. When was the company founded?
3. What's their annual revenue range?
4. Are they in startup, growth, or mature phase?

Be casual and supportive.""",

            'market_position': f"""Let's understand their market position.
Company info: {json.dumps(answers.get('company_details', {}), indent=2)}

Ask about:
1. Who are their main competitors?
2. What's their market share estimate?
3. What makes them unique/different?
4. What's their target customer segment?

Sound like a strategic advisor.""",

            'goals_objectives': f"""Now for the strategy side.
Market info: {json.dumps(answers.get('market_position', {}), indent=2)}

Ask about their goals:
1. What are their top 3 business goals for next year?
2. Where do they want to be in 3 years?
3. What does success look like for them?
4. Are they looking to expand, improve, or disrupt?

Be enthusiastic about their ambitions.""",

            'challenges': f"""Understanding their challenges helps us serve them better.
Goals: {json.dumps(answers.get('goals_objectives', {}), indent=2)}

Ask about:
1. What are their biggest business challenges?
2. What's their biggest competitive pressure?
3. What keeps them up at night?
4. Where do they see gaps vs competitors?

Be empathetic and supportive.""",

            'resources': f"""Let's understand what they have to work with.
Challenges: {json.dumps(answers.get('challenges', {}), indent=2)}

Ask about:
1. Budget for competitive intelligence/strategy (rough estimate)?
2. Team size for strategy/marketing?
3. What tools/systems do they currently use?
4. Do they have data analysis capabilities?

Be practical and non-judgmental.""",

            'preferences': f"""Finally, how can we serve them best?
Resources: {json.dumps(answers.get('resources', {}), indent=2)}

Ask about:
1. How often do they want competitive intelligence? (weekly, monthly, quarterly?)
2. What's most important to them? (trends, threats, opportunities?)
3. Preferred communication style? (detailed reports, executive summaries, dashboards?)
4. Any specific competitors they want to track?

Be consultative."""
        }
        
        return prompts.get(section, "Tell me more about your business.")
    
    def continue_conversation(self, user_response: str) -> str:
        """Continue the onboarding conversation"""
        try:
            section = self.sections[self.current_section]
            
            # Store user response
            self.conversation_history.append({
                'type': 'user',
                'content': user_response,
                'section': section
            })
            
            # Get AI response
            prompt = f"""You're an AI advisor in the middle of onboarding a user. 
You've been asking about {section.replace('_', ' ')}.

User just said: "{user_response}"

Based on this response:
1. Acknowledge their answer warmly
2. Extract and remember key info
3. Ask the next logical follow-up question OR if you've covered this section well, transition to wrapping it up

Keep it natural, conversational, and encouraging. Ask one question at a time."""
            
            ai_response = self.ollama.chat(prompt)
            
            # Store AI response
            self.conversation_history.append({
                'type': 'assistant',
                'content': ai_response,
                'section': section
            })
            
            return ai_response
        except Exception as e:
            logger.error(f"Error in conversation: {e}")
            return f"Let me understand that better... {str(e)}"
    
    def move_to_next_section(self) -> bool:
        """Move to next onboarding section"""
        if self.current_section < len(self.sections) - 1:
            self.current_section += 1
            return True
        return False
    
    def extract_section_data(self) -> Dict[str, Any]:
        """Extract and organize data from conversation for current section"""
        try:
            section = self.sections[self.current_section]
            section_responses = [
                msg for msg in self.conversation_history 
                if msg.get('section') == section and msg['type'] == 'user'
            ]
            
            # Use LLM to extract structured data from conversation
            responses_text = "\n".join([msg['content'] for msg in section_responses])
            
            extraction_prompt = f"""From this conversation about {section.replace('_', ' ')}, extract key information as JSON.

Conversation:
{responses_text}

Extract relevant fields and return ONLY valid JSON (no markdown, no explanation). Example format for personal_info:
{{"name": "...", "role": "...", "experience": "..."}}

Return just the JSON."""
            
            result_text = self.ollama.chat(extraction_prompt)
            
            try:
                extracted_data = parse_ollama_json(result_text)
                self.profile[section] = extracted_data
                logger.info(f"Extracted {section} data")
                return extracted_data
            except json.JSONDecodeError:
                logger.warning(f"Could not parse extracted data for {section}")
                self.profile[section] = {'raw_responses': responses_text}
                return self.profile[section]
        except Exception as e:
            logger.error(f"Error extracting section data: {e}")
            return {}
    
    def get_next_prompt(self) -> str:
        """Get the next conversational prompt"""
        section = self.sections[self.current_section]
        return self._get_section_prompt(section, self.profile)
    
    def complete_onboarding(self) -> Dict[str, Any]:
        """Finalize the onboarding and generate complete profile"""
        try:
            # Extract data from all sections
            for section in self.sections:
                self.current_section = self.sections.index(section)
                self.extract_section_data()
            
            # Generate profile summary
            summary_prompt = f"""Based on this user profile data, generate a brief executive summary:

Profile Data:
{json.dumps(self.profile, indent=2)}

Generate a 2-3 sentence summary of who this user is, their business, and what they're trying to achieve.
Format: Just the summary text, no JSON."""
            
            summary = self.ollama.chat(summary_prompt)
            
            # Finalize profile
            self.profile['onboarding_status'] = 'completed'
            self.profile['summary'] = summary
            self.profile['completed_at'] = datetime.now().isoformat()
            
            logger.info(f"Onboarding completed for {self.user_id}")
            return self.profile
        except Exception as e:
            logger.error(f"Error completing onboarding: {e}")
            self.profile['onboarding_status'] = 'error'
            return self.profile


class InteractiveOnboarding:
    """Main interactive onboarding session"""
    
    def __init__(self):
        self.profile_manager = ProfileManager()
        self.conversation = None
        self.user_id = None
    
    def print_header(self):
        """Print welcome header"""
        print("\n" + "="*70)
        print("🎯 WELCOME TO COMPETITIVE INTELLIGENCE ONBOARDING")
        print("="*70)
        print("\nI'm your AI advisor. I'll help you set up your competitive")
        print("intelligence profile in a natural conversation.")
        print("\nThis usually takes 10-15 minutes.")
        print("-"*70 + "\n")
    
    def get_user_id(self) -> str:
        """Get or create user ID"""
        print("First, let's identify you:")
        print(f"\nExisting profiles: {', '.join(self.profile_manager.list_profiles()) or 'None yet'}\n")
        
        choice = input("(1) Create new profile  (2) Load existing profile\nChoice: ").strip()
        
        if choice == "2":
            user_id = input("Enter your user ID: ").strip()
            if self.profile_manager.load_profile(user_id):
                print(f"✅ Loading profile for {user_id}")
                return user_id
            else:
                print("❌ Profile not found. Creating new one.")
                choice = "1"
        
        if choice == "1":
            user_id = input("Create a unique user ID (e.g., john_smith_01): ").strip()
            if not user_id:
                user_id = f"user_{datetime.now().timestamp()}"
            print(f"✅ New profile created: {user_id}")
            return user_id
        
        return self.get_user_id()
    
    def run_onboarding(self):
        """Run the complete onboarding flow"""
        self.print_header()
        
        # Get user ID
        self.user_id = self.get_user_id()
        
        # Check if existing profile should be updated
        existing = self.profile_manager.load_profile(self.user_id)
        if existing and existing.get('onboarding_status') == 'completed':
            print(f"\n📋 You already have a complete profile from {existing.get('created_at', 'earlier')}")
            update = input("Would you like to update it? (y/n): ").strip().lower()
            if update != 'y':
                self._show_profile_menu(existing)
                return
        
        # Start conversation
        print(f"\n🤖 Starting conversation for {self.user_id}...")
        print("-"*70 + "\n")
        
        self.conversation = OnboardingConversation(self.user_id)
        
        # Run through sections
        for section_idx in range(len(self.conversation.sections)):
            self.conversation.current_section = section_idx
            section_name = self.conversation.sections[section_idx]
            
            print(f"\n📍 Section {section_idx + 1}/{len(self.conversation.sections)}: {section_name.replace('_', ' ').title()}")
            print("-"*70)
            
            # Get initial prompt
            prompt = self.conversation.get_next_prompt()
            print(f"\n🤖 Assistant: {prompt}\n")
            
            # Conversation loop for this section
            responses_count = 0
            while responses_count < 4:  # Allow 3-4 exchanges per section
                user_input = input("You: ").strip()
                
                if not user_input:
                    continue
                
                if user_input.lower() in ['next', 'done', 'continue']:
                    print("\n✅ Moving to next section...")
                    break
                
                # Continue conversation
                ai_response = self.conversation.continue_conversation(user_input)
                print(f"\n🤖 Assistant: {ai_response}\n")
                
                responses_count += 1
                
                # Check if user wants to move on
                if responses_count >= 3:
                    next_prompt = input("Continue this section? (y/n): ").strip().lower()
                    if next_prompt != 'y':
                        break
        
        # Complete onboarding
        print("\n" + "="*70)
        print("✨ COMPLETING YOUR PROFILE...")
        print("="*70)
        print("\nAnalyzing your responses and generating your profile...")
        
        final_profile = self.conversation.complete_onboarding()
        
        # Save profile
        if self.profile_manager.save_profile(self.user_id, final_profile):
            print("\n✅ Profile saved successfully!")
        
        # Show profile
        self._show_profile_summary(final_profile)
    
    def _show_profile_summary(self, profile: Dict[str, Any]):
        """Display profile summary"""
        print("\n" + "="*70)
        print("📊 YOUR PROFILE SUMMARY")
        print("="*70)
        
        print(f"\n👤 User ID: {profile['user_id']}")
        print(f"📅 Created: {profile.get('created_at', 'N/A')}")
        print(f"✓ Status: {profile.get('onboarding_status', 'unknown')}")
        
        if profile.get('summary'):
            print(f"\n📝 Summary:\n{profile['summary']}")
        
        print("\n📋 Profile Sections Completed:")
        for section in profile.get('', []):
            if section in ['personal_info', 'business_info', 'company_details', 'market_position', 'goals_objectives', 'challenges', 'resources', 'preferences']:
                data = profile.get(section, {})
                print(f"\n  [{section.replace('_', ' ').title()}]")
                if isinstance(data, dict):
                    for key, value in list(data.items())[:3]:
                        print(f"    • {key}: {str(value)[:60]}...")
        
        print("\n" + "="*70)
        print("✅ Your profile is ready to use with Chat_and_Decision.py!")
        print("="*70 + "\n")
    
    def _show_profile_menu(self, profile: Dict[str, Any]):
        """Show options for existing profile"""
        print("\n" + "="*70)
        print("📊 PROFILE MANAGEMENT")
        print("="*70)
        
        while True:
            print("\n[1] View full profile")
            print("[2] Update profile")
            print("[3] Export profile")
            print("[0] Exit")
            
            choice = input("\nChoice: ").strip()
            
            if choice == "1":
                print("\n" + json.dumps(profile, indent=2))
            elif choice == "2":
                print("Updating profile...")
                update = input("Would you like to restart onboarding? (y/n): ").strip().lower()
                if update == 'y':
                    self.run_onboarding()
                break
            elif choice == "3":
                export_path = f"profile_export_{profile['user_id']}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
                with open(export_path, 'w') as f:
                    json.dump(profile, f, indent=2)
                print(f"✅ Profile exported to: {export_path}")
            elif choice == "0":
                break
            else:
                print("❌ Invalid choice")
    
    def view_all_profiles(self):
        """View all available profiles"""
        profiles = self.profile_manager.list_profiles()
        
        if not profiles:
            print("\n📋 No profiles found yet.")
            return
        
        print("\n📋 AVAILABLE PROFILES:")
        print("-"*70)
        
        for idx, user_id in enumerate(profiles, 1):
            profile = self.profile_manager.load_profile(user_id)
            if profile:
                created = profile.get('created_at', 'Unknown')
                status = profile.get('onboarding_status', 'Unknown')
                summary = profile.get('summary', 'No summary')[:60]
                print(f"\n{idx}. {user_id}")
                print(f"   Status: {status}")
                print(f"   Created: {created}")
                print(f"   Summary: {summary}...")


def main():
    """Main entry point"""
    onboarding = InteractiveOnboarding()
    
    while True:
        print("\n" + "="*70)
        print("🎯 COMPETITIVE INTELLIGENCE PROFILE SYSTEM")
        print("="*70)
        print("\n[1] Start/Continue Onboarding")
        print("[2] View All Profiles")
        print("[3] Load Existing Profile")
        print("[0] Exit")
        
        choice = input("\nChoice: ").strip()
        
        if choice == "1":
            onboarding.run_onboarding()
        elif choice == "2":
            onboarding.view_all_profiles()
        elif choice == "3":
            user_id = input("Enter user ID: ").strip()
            profile = onboarding.profile_manager.load_profile(user_id)
            if profile:
                onboarding._show_profile_summary(profile)
            else:
                print("❌ Profile not found")
        elif choice == "0":
            print("\n✅ Goodbye!")
            break
        else:
            print("❌ Invalid choice")


if __name__ == "__main__":
    main()
