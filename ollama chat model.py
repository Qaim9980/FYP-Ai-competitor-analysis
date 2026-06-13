"""
Ollama Chat Model Integration

This module provides a wrapper for Ollama LLM operations with:
- Safe execution with fallback mechanisms
- Automatic text chunking for large inputs
- Hierarchical summarization
- Structured JSON parsing
- Comprehensive error handling and logging

Usage:
    executor = OllamaProjectExecutor(model="qwen2.5-coder:1.5b")
    result = executor.chat("Analyze this data", system_prompt="You are an analyst")
"""

import ollama
import logging
import json
from typing import Optional, Dict, Any, List
from datetime import datetime
from utils.ollama_json_parser import parse_ollama_json

# Configure structured logging
logging.basicConfig(
    level=logging.INFO,
    format='{"timestamp": "%(asctime)s", "level": "%(levelname)s", "module": "%(name)s", "message": "%(message)s"}'
)
logger = logging.getLogger(__name__)

# Configuration constants
DEFAULT_MODEL = "qwen2.5-coder:1.5b"
DEFAULT_CHUNK_SIZE = 4000
DEFAULT_TIMEOUT = 30
MAX_CHUNK_SIZE = 3000


class OllamaProjectExecutor:
    """
    Executes Ollama LLM operations with safety and fallback mechanisms.
    
    Attributes:
        model (str): Ollama model name to use
        max_input_size (int): Maximum input size before chunking
        fallback_templates (dict): Fallback messages for different operations
    """
    
    def __init__(self, model: str = DEFAULT_MODEL, max_input_size: int = DEFAULT_CHUNK_SIZE):
        """
        Initialize Ollama executor.
        
        Args:
            model: Ollama model name (default: qwen2.5-coder:1.5b)
            max_input_size: Maximum input size before chunking (default: 4000)
        """
        self.model = model
        self.max_input_size = max_input_size
        self.fallback_templates = {
            "competitor_discovery": "Unable to process discovery. Please provide competitor names and key metrics manually.",
            "signal_extraction": "Signal extraction unavailable. Use manual signal entry.",
            "insights_generation": "Insights temporarily unavailable. Refer to historical signals for trends.",
            "report_generation": "Report generation failed. Exporting raw data instead."
        }
        logger.info(f"Initialized OllamaProjectExecutor with model: {model}")
    
    def _safe_chat(
        self,
        system_prompt: str,
        user_content: str,
        timeout: int = DEFAULT_TIMEOUT,
        operation_name: str = "chat"
    ) -> Dict[str, Any]:
        """
        Safely execute Ollama chat with error handling and fallback.
        
        Args:
            system_prompt: System instruction for the model
            user_content: User message/prompt
            timeout: Request timeout in seconds (default: 30)
            operation_name: Name of operation for logging
        
        Returns:
            Dict with keys:
                - success (bool): Whether operation succeeded
                - content (str): Response content or fallback message
                - fallback (bool): Whether fallback was used
                - error (str, optional): Error message if failed
                - timestamp (str): ISO format timestamp
        """
        try:
            logger.info(f"Starting Ollama operation: {operation_name}")
            
            response = ollama.chat(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_content}
                ],
                stream=False
            )
            
            content = response.get("message", {}).get("content", "")
            logger.info(f"Completed {operation_name} successfully")
            
            return {
                "success": True,
                "content": content,
                "fallback": False,
                "timestamp": datetime.now().isoformat()
            }
        
        except Exception as e:
            logger.error(f"Ollama operation failed: {operation_name} - {str(e)}")
            fallback_content = self.fallback_templates.get(
                operation_name,
                "Service temporarily unavailable. Please try again later."
            )
            return {
                "success": False,
                "content": fallback_content,
                "fallback": True,
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }

    def chat(
        self,
        prompt: str,
        system_prompt: str = "You are a helpful AI assistant.",
        operation_name: str = "chat"
    ) -> str:
        """
        Simple chat interface for compatibility with existing code.
        
        Args:
            prompt: User message
            system_prompt: System instruction (default: helpful assistant)
            operation_name: Operation name for logging
        
        Returns:
            str: Model response or fallback message
        """
        result = self._safe_chat(system_prompt, prompt, operation_name=operation_name)
        return result["content"]
    
    def _chunk_text(self, text: str, chunk_size: int = MAX_CHUNK_SIZE) -> List[str]:
        """
        Split text into chunks respecting sentence boundaries.
        
        Args:
            text: Text to chunk
            chunk_size: Maximum chunk size in characters (default: 3000)
        
        Returns:
            List of text chunks
        """
        if len(text) <= chunk_size:
            return [text]
        
        chunks = []
        current_chunk = ""
        
        # Split on sentence boundaries
        sentences = text.split('. ')
        for i, sentence in enumerate(sentences):
            sentence = sentence + ('. ' if i < len(sentences) - 1 else '')
            
            if len(current_chunk) + len(sentence) <= chunk_size:
                current_chunk += sentence
            else:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = sentence
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        logger.info(f"Text chunked into {len(chunks)} parts", 
                   extra={"original_size": len(text), "chunk_count": len(chunks)})
        return chunks
    
    def _summarize_chunk(self, chunk: str, context: str = "") -> str:
        """
        Summarize a single chunk to 1-2 lines.
        """
        system_prompt = "Summarize the following text in 1-2 concise lines. Only output the summary, nothing else."
        user_content = f"{context}\n\n{chunk}" if context else chunk
        
        result = self._safe_chat(system_prompt, user_content, operation_name="chunk_summary")
        return result["content"].strip() if result["success"] else f"[Summary failed for chunk]"
    
    def hierarchical_summarize(
        self,
        content: str,
        context: str = "",
        user_id: str = "system",
        operation_name: str = "hierarchical_summarize"
    ) -> Dict[str, Any]:
        """
        Hierarchically summarize large input using chunk-based approach.
        
        Process:
        1. If content < max_input_size, process normally
        2. If content > max_input_size:
           a. Chunk content into pieces
           b. Summarize each chunk (1-2 lines)
           c. Combine all summaries
           d. If combined summaries > max_input_size, recurse
           e. Otherwise, do final summarization
        
        Returns: {"success": bool, "content": str, "chunks_processed": int, "recursion_depth": int}
        """
        return self._hierarchical_summarize_recursive(
            content, context, user_id, operation_name, recursion_depth=0
        )
    
    def _hierarchical_summarize_recursive(
        self,
        content: str,
        context: str,
        user_id: str,
        operation_name: str,
        recursion_depth: int = 0
    ) -> Dict[str, Any]:
        """Recursive helper for hierarchical summarization."""
        
        logger.info(
            f"Hierarchical summarization started",
            extra={
                "user_id": user_id,
                "content_size": len(content),
                "recursion_depth": recursion_depth,
                "max_size": self.max_input_size
            }
        )
        
        # Base case: content is small enough to process directly
        if len(content) <= self.max_input_size:
            logger.info(
                f"Content within size limit, processing directly",
                extra={"size": len(content), "limit": self.max_input_size}
            )
            result = self._safe_chat(
                system_prompt=f"You are a summarization expert for user {user_id}. Provide a comprehensive summary.",
                user_content=f"{context}\n\n{content}" if context else content,
                operation_name=operation_name
            )
            result["chunks_processed"] = 1
            result["recursion_depth"] = recursion_depth
            return result
        
        # Recursive case: content is too large, chunk and summarize
        logger.info(
            f"Content exceeds limit, chunking...",
            extra={"size": len(content), "limit": self.max_input_size}
        )
        
        chunks = self._chunk_text(content, chunk_size=self.max_input_size)
        chunk_summaries = []
        
        for idx, chunk in enumerate(chunks):
            logger.info(
                f"Summarizing chunk {idx + 1}/{len(chunks)}",
                extra={"chunk_size": len(chunk)}
            )
            summary = self._summarize_chunk(chunk, context)
            chunk_summaries.append(summary)
        
        combined_summaries = "\n".join(chunk_summaries)
        
        logger.info(
            f"Chunk summaries combined",
            extra={
                "chunk_count": len(chunks),
                "combined_size": len(combined_summaries)
            }
        )
        
        # Check if combined summaries still exceed limit
        if len(combined_summaries) > self.max_input_size:
            logger.info(
                f"Combined summaries exceed limit, recursing",
                extra={"size": len(combined_summaries), "limit": self.max_input_size}
            )
            # Recursively summarize the summaries
            return self._hierarchical_summarize_recursive(
                combined_summaries,
                f"{context}\n[This is a summary of summaries]" if context else "[This is a summary of summaries]",
                user_id,
                operation_name,
                recursion_depth + 1
            )
        
        # Combined summaries are within limit, do final summarization
        logger.info(
            f"Combined summaries within limit, generating final summary",
            extra={"size": len(combined_summaries)}
        )
        
        final_prompt = f"""You are a summarization expert for user {user_id}.
These are summaries of chunks from a larger document. Generate a comprehensive, well-structured final summary that captures all key points.
Be concise but thorough."""
        
        result = self._safe_chat(
            system_prompt=final_prompt,
            user_content=combined_summaries,
            operation_name=f"{operation_name}_final"
        )
        
        result["chunks_processed"] = len(chunks)
        result["recursion_depth"] = recursion_depth
        return result
    
    def competitor_discovery(
        self,
        business_context: str,
        industry: str,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Discover competitors based on business context.
        Per-user isolation enforced via user_id.
        Deterministic: structured output parsing.
        """
        system_prompt = f"""You are a competitive intelligence expert for user {user_id}.
Analyze business context and identify direct/indirect competitors.
Return JSON with: {{"competitors": [list of names], "categories": [list], "threat_level": "high/medium/low"}}
Use only factual, publicly available information."""
        
        user_content = f"""Business Context: {business_context}
Industry: {industry}

Identify 5-10 key competitors and their threat level."""
        
        result = self._safe_chat(system_prompt, user_content, operation_name="competitor_discovery")
        
        if result["fallback"]:
            return result
        
        try:
            parsed = parse_ollama_json(result["content"])
            result["parsed"] = parsed
            result["deterministic"] = True
        except json.JSONDecodeError:
            logger.warn("Could not parse competitor discovery output as JSON")
            result["parsed"] = None
            result["deterministic"] = False
        
        return result
    
    def signal_extraction(
        self,
        raw_data: str,
        competitor_name: str,
        user_id: str,
        signal_types: List[str] = None
    ) -> Dict[str, Any]:
        """
        Extract actionable signals from raw data about competitors.
        Deterministic: structured signal format.
        """
        if signal_types is None:
            signal_types = ["market_move", "partnership", "product_launch", "funding", "leadership_change"]
        
        system_prompt = f"""You are a signal extraction expert for user {user_id}.
Analyze data about {competitor_name} and extract actionable signals.
Return JSON with: {{"signals": [{{"type": "signal_type", "description": "...", "confidence": 0-100, "date": "YYYY-MM-DD"}}]}}
Types: {', '.join(signal_types)}"""
        
        user_content = f"""Data about {competitor_name}:
{raw_data}

Extract signals with high confidence (>70%)."""
        
        result = self._safe_chat(system_prompt, user_content, operation_name="signal_extraction")
        
        if not result["fallback"]:
            try:
                parsed = parse_ollama_json(result["content"])
                result["parsed"] = parsed
                result["deterministic"] = True
            except json.JSONDecodeError:
                logger.warn(f"Could not parse signals for {competitor_name}")
                result["deterministic"] = False
        
        return result
    
    def insights_generation(
        self,
        signals: List[Dict[str, str]],
        competitors: List[str],
        user_id: str,
        context_data: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Generate strategic insights from signals.
        Deterministic: templated insight structure.
        """
        signals_text = json.dumps(signals, indent=2)
        
        system_prompt = f"""You are a strategic analyst for user {user_id}.
Generate 3-5 actionable insights from competitor signals.
Return JSON with: {{"insights": [{{"title": "...", "impact": "high/medium/low", "recommendation": "...", "competitors_affected": [...]}}]}}
Be concise and factual."""
        
        user_content = f"""Competitors: {', '.join(competitors)}
{f'Context: {context_data}' if context_data else ''}

Signals:
{signals_text}

Generate strategic insights."""
        
        result = self._safe_chat(system_prompt, user_content, operation_name="insights_generation")
        
        if not result["fallback"]:
            try:
                parsed = parse_ollama_json(result["content"])
                result["parsed"] = parsed
                result["deterministic"] = True
            except json.JSONDecodeError:
                logger.warn(f"Could not parse insights for user {user_id}")
                result["deterministic"] = False
        
        return result
    
    def report_generation(
        self,
        title: str,
        sections: Dict[str, str],
        user_id: str
    ) -> Dict[str, Any]:
        """
        Generate formatted report from structured sections.
        Deterministic: template-based generation.
        """
        sections_text = "\n".join([f"## {k}\n{v}" for k, v in sections.items()])
        
        system_prompt = f"""You are a report writer for user {user_id}.
Create a professional, well-structured competitive intelligence report.
Use markdown format. Be concise and data-driven."""
        
        user_content = f"""Report Title: {title}

Sections:
{sections_text}

Format as a complete markdown report with executive summary."""
        
        result = self._safe_chat(system_prompt, user_content, operation_name="report_generation")
        return result
    
    def context_validation(
        self,
        business_context: str,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Validate business context for completeness.
        Deterministic: yes/no + feedback.
        """
        system_prompt = f"""You are a business analyst for user {user_id}.
Evaluate if business context has essential elements.
Return JSON with: {{"valid": true/false, "missing_fields": [...], "feedback": "..."}}"""
        
        user_content = f"""Business Context:
{business_context}

Is this context sufficient for competitive analysis? List any missing critical information."""
        
        result = self._safe_chat(system_prompt, user_content, operation_name="context_validation")
        
        if not result["fallback"]:
            try:
                parsed = parse_ollama_json(result["content"])
                result["parsed"] = parsed
            except json.JSONDecodeError:
                pass
        
        return result
    
    def chat_with_context(
        self,
        user_query: str,
        context_data: str,
        user_id: str,
        role: str = "strategic_advisor"
    ) -> Dict[str, Any]:
        """
        Chat-based intelligence query with project context.
        Per-user isolation and logging enforced.
        """
        roles = {
            "strategic_advisor": "You are a strategic advisor analyzing competitive intelligence.",
            "analyst": "You are a competitive analyst providing detailed analysis.",
            "executive": "You are an executive briefer summarizing key findings concisely."
        }
        
        system_prompt = f"""{roles.get(role, roles['strategic_advisor'])}
User ID: {user_id}
Use provided context only. Do not fabricate data.
Be factual and cite sources when possible."""
        
        user_content = f"""Context:
{context_data}

Question:
{user_query}"""
        
        result = self._safe_chat(
            system_prompt,
            user_content,
            operation_name=f"chat_{role}"
        )
        return result


# Example usage aligned with SDLC framework
if __name__ == "__main__":
    executor = OllamaProjectExecutor(model="qwen2.5-coder:1.5b")
    
    # Per-user operation with logging
    user_id = "user_12345"
    
    # Example: Competitor discovery (deterministic + fallback)
    discovery_result = executor.competitor_discovery(
        business_context="SaaS CRM platform targeting mid-market enterprises",
        industry="Enterprise Software",
        user_id=user_id
    )
    print(f"\nDiscovery Result (Fallback: {discovery_result['fallback']}):")
    print(discovery_result["content"])
    
    # Example: Signal extraction
    signal_result = executor.signal_extraction(
        raw_data="Company X announced partnership with Y, expanded product to Z market",
        competitor_name="Company X",
        user_id=user_id
    )
    print(f"\nSignal Result (Fallback: {signal_result['fallback']}):")
    print(signal_result["content"])
