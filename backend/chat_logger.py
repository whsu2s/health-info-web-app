"""
Chat Logger - Logs all conversations, searches, and user feedback
Stores logs in JSON format with timestamps and session tracking
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any

class ChatLogger:
    def __init__(self, log_dir: str = "logs"):
        """
        Initialize the chat logger.
        
        Args:
            log_dir: Directory to store log files
        """
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)
        
        # Separate log files for different types of events
        self.chat_log_file = self.log_dir / "chat_log.jsonl"
        self.search_log_file = self.log_dir / "search_log.jsonl"
        self.feedback_log_file = self.log_dir / "feedback_log.jsonl"
        
        print(f"✓ ChatLogger initialized. Logs in: {self.log_dir}")
    
    def _get_timestamp(self) -> str:
        """Get current timestamp in ISO format"""
        return datetime.now().isoformat()
    
    def _append_to_file(self, file_path: Path, data: Dict[Any, Any]):
        """Append a JSON line to a log file"""
        with open(file_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(data, ensure_ascii=False) + '\n')
    
    def log_chat_message(
        self,
        session_id: str,
        user_message: str,
        assistant_response: str,
        intent_action: str,
        metadata: Optional[Dict] = None
    ):
        """
        Log a chat interaction.
        
        Args:
            session_id: Unique session identifier
            user_message: User's input message
            assistant_response: Assistant's response
            intent_action: "search" or "chat"
            metadata: Additional metadata (optional)
        """
        log_entry = {
            "timestamp": self._get_timestamp(),
            "session_id": session_id,
            "type": "chat",
            "user_message": user_message,
            "assistant_response": assistant_response,
            "intent_action": intent_action,
            "metadata": metadata or {}
        }
        
        self._append_to_file(self.chat_log_file, log_entry)
        print(f"📝 Logged chat: session={session_id}, action={intent_action}")
    
    def log_search(
        self,
        session_id: str,
        user_query: str,
        keywords: list,
        num_results: int,
        articles: list,
        metadata: Optional[Dict] = None
    ):
        """
        Log a search operation.
        
        Args:
            session_id: Unique session identifier
            user_query: Original user query
            keywords: Extracted keywords used for search
            num_results: Number of articles found
            articles: List of article titles/URLs
            metadata: Additional metadata (optional)
        """
        log_entry = {
            "timestamp": self._get_timestamp(),
            "session_id": session_id,
            "type": "search",
            "user_query": user_query,
            "keywords": keywords,
            "num_results": num_results,
            "articles": [
                {"title": art.get("title", ""), "url": art.get("url", "")}
                for art in articles
            ],
            "metadata": metadata or {},
            "feedback_id": f"{session_id}_{self._get_timestamp()}"  # Unique ID for feedback
        }
        
        self._append_to_file(self.search_log_file, log_entry)
        print(f"🔍 Logged search: session={session_id}, keywords={keywords}, results={num_results}")
        
        return log_entry["feedback_id"]  # Return ID for feedback linking
    
    def log_feedback(
        self,
        session_id: str,
        feedback_id: str,
        feedback_type: str,  # "good" or "bad"
        keywords: list,
        comment: Optional[str] = None,
        metadata: Optional[Dict] = None
    ):
        """
        Log user feedback on search results.
        
        Args:
            session_id: Unique session identifier
            feedback_id: ID linking to the search log entry
            feedback_type: "good" or "bad"
            keywords: Keywords that were searched
            comment: Optional comment from user
            metadata: Additional metadata (optional)
        """
        log_entry = {
            "timestamp": self._get_timestamp(),
            "session_id": session_id,
            "type": "feedback",
            "feedback_id": feedback_id,
            "feedback_type": feedback_type,
            "keywords": keywords,
            "comment": comment,
            "metadata": metadata or {}
        }
        
        self._append_to_file(self.feedback_log_file, log_entry)
        print(f"👍/👎 Logged feedback: session={session_id}, type={feedback_type}, keywords={keywords}")
    
    def get_session_history(self, session_id: str) -> Dict[str, list]:
        """
        Get all logs for a specific session.
        
        Returns:
            Dict with keys: "chats", "searches", "feedback"
        """
        history = {
            "chats": [],
            "searches": [],
            "feedback": []
        }
        
        # Read chat logs
        if self.chat_log_file.exists():
            with open(self.chat_log_file, 'r', encoding='utf-8') as f:
                for line in f:
                    entry = json.loads(line)
                    if entry["session_id"] == session_id:
                        history["chats"].append(entry)
        
        # Read search logs
        if self.search_log_file.exists():
            with open(self.search_log_file, 'r', encoding='utf-8') as f:
                for line in f:
                    entry = json.loads(line)
                    if entry["session_id"] == session_id:
                        history["searches"].append(entry)
        
        # Read feedback logs
        if self.feedback_log_file.exists():
            with open(self.feedback_log_file, 'r', encoding='utf-8') as f:
                for line in f:
                    entry = json.loads(line)
                    if entry["session_id"] == session_id:
                        history["feedback"].append(entry)
        
        return history
    
    def get_all_sessions(self) -> list:
        """Get list of all unique session IDs"""
        sessions = set()
        
        for log_file in [self.chat_log_file, self.search_log_file, self.feedback_log_file]:
            if log_file.exists():
                with open(log_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        entry = json.loads(line)
                        sessions.add(entry["session_id"])
        
        return sorted(list(sessions))
    
    def get_feedback_stats(self) -> Dict[str, Any]:
        """Get statistics on user feedback"""
        stats = {
            "total_feedback": 0,
            "good": 0,
            "bad": 0,
            "by_keywords": {}
        }
        
        if self.feedback_log_file.exists():
            with open(self.feedback_log_file, 'r', encoding='utf-8') as f:
                for line in f:
                    entry = json.loads(line)
                    stats["total_feedback"] += 1
                    
                    feedback_type = entry["feedback_type"]
                    if feedback_type == "good":
                        stats["good"] += 1
                    elif feedback_type == "bad":
                        stats["bad"] += 1
                    
                    # Track by keywords
                    for keyword in entry.get("keywords", []):
                        if keyword not in stats["by_keywords"]:
                            stats["by_keywords"][keyword] = {"good": 0, "bad": 0}
                        stats["by_keywords"][keyword][feedback_type] += 1
        
        return stats


# Singleton instance
_logger = None

def get_logger() -> ChatLogger:
    """Get or create the ChatLogger instance."""
    global _logger
    if _logger is None:
        _logger = ChatLogger()
    return _logger